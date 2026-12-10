# SPDX-License-Identifier: AGPL-3.0-or-later
"""The AI assistant, stage 2: switched on in two places, the AI assistant permission, PHAEMA's own sign-in for AI
apps (OAuth 2.1 with PKCE: metadata, agreeing, codes, tokens, refresh, apps with and without a secret, apps that
register themselves, revocation), Microsoft Entra ID tokens, each person's list of sign-ins, and housekeeping."""
import base64
import hashlib
import json
import secrets
import time
from datetime import date, timedelta
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from django.utils import timezone

from apps.ai import entra, oauth
from apps.ai.models import AiApp, Connection, SignInCode, ToolCall
from apps.connectors import sso
from apps.connectors.models import SsoIdentity
from apps.core.models import AccessArea, ApiToken, ModuleSettings, StaffProfile
from apps.core.roles import SURVEYORS, VIEWERS

BASE = "https://phaema.example.gov.uk"
RETURN = "http://localhost:33418/oauth/callback"
TENANT = "https://login.microsoftonline.com/tenant-id/v2.0"
AUDIENCE = "11111111-2222-3333-4444-555555555555"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def _switched_on(settings, db):
    settings.PHAEMA_AI_ASSISTANT = True
    settings.PHAEMA_AI_API_TOKENS = False
    settings.PHAEMA_AI_PERSONAL_DATA = "withheld"
    settings.PHAEMA_AI_CALLS_PER_HOUR = 60
    settings.PHAEMA_AI_ALLOWED_ORIGINS = []
    settings.PHAEMA_AI_SESSION_HOURS = 10
    settings.PHAEMA_AI_ENTRA_AUDIENCES = []
    settings.PHAEMA_BASE_URL = BASE
    module = ModuleSettings.load()
    module.ai_assistant_enabled = True
    module.ai_assistant_roles = []
    module.ai_dynamic_clients = False
    module.save()


@pytest.fixture
def ai_area(db):
    return AccessArea.objects.create(code="ai", name="AI assistant", modules=["assistant"])


@pytest.fixture
def sue(make_user, ai_area):
    """A surveyor with the AI assistant (she joins every access area, including the AI one)."""
    return make_user("sue", SURVEYORS, first_name="Sue", last_name="Surveyor")


@pytest.fixture
def app(db):
    found = AiApp(name="Claude Desktop", redirect_uris=[RETURN])
    found.new_client_id()
    found.save()
    return found


def pkce():
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


def ask(client, app, challenge, **extra):
    query = {"response_type": "code", "client_id": app.client_id, "redirect_uri": RETURN, "state": "xyz",
             "code_challenge": challenge, "code_challenge_method": "S256", "scope": "ai.read",
             "resource": BASE + "/mcp", **extra}
    return client.get("/oauth/authorize", query)


def agree(client, app, challenge, decision="allow", **extra):
    response = ask(client, app, challenge, **extra)
    assert response.status_code == 200, response.content
    fields = {k: v for k, v in response.context["fields"].items()}
    return client.post("/oauth/authorize", {**fields, "decision": decision})


def returned(response):
    assert response.status_code == 302, response.content
    assert response["Location"].startswith(RETURN + "?")
    return {k: v[0] for k, v in parse_qs(urlsplit(response["Location"]).query).items()}


def sign_in(client, user, app):
    """The whole flow, as an AI app on the person's computer would do it. Returns the token answer."""
    client.force_login(user)
    verifier, challenge = pkce()
    code = returned(agree(client, app, challenge))["code"]
    client.logout()
    response = client.post("/oauth/token", {"grant_type": "authorization_code", "code": code, "redirect_uri": RETURN,
                                            "code_verifier": verifier, "client_id": app.client_id,
                                            "resource": BASE + "/mcp"})
    assert response.status_code == 200, response.content
    return response.json()


def mcp(client, token, method="tools/list", params=None):
    return client.post("/mcp", data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}),
                       content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {token}")


# Switched on in two places

@pytest.mark.parametrize("path", ["/mcp", "/.well-known/oauth-protected-resource/mcp",
                                  "/.well-known/oauth-authorization-server", "/oauth/authorize", "/oauth/token",
                                  "/oauth/register", "/account/ai-assistant/"])
def test_everything_is_hidden_until_both_switches_are_on(client, settings, sue, path):
    client.force_login(sue)
    settings.PHAEMA_AI_ASSISTANT = False
    assert client.post(path).status_code == 404
    settings.PHAEMA_AI_ASSISTANT = True
    module = ModuleSettings.load()
    module.ai_assistant_enabled = False
    module.save()
    assert client.post(path).status_code == 404


def test_metadata_tells_an_app_where_to_sign_in(client):
    resource = client.get("/.well-known/oauth-protected-resource/mcp").json()
    assert resource["resource"] == BASE + "/mcp"
    assert resource["authorization_servers"] == [BASE]
    assert resource["scopes_supported"] == ["ai.read"]
    server = client.get("/.well-known/oauth-authorization-server").json()
    assert server["issuer"] == BASE
    assert server["authorization_endpoint"] == BASE + "/oauth/authorize"
    assert server["token_endpoint"] == BASE + "/oauth/token"
    assert server["code_challenge_methods_supported"] == ["S256"]
    assert "registration_endpoint" not in server  # apps cannot register themselves unless allowed
    module = ModuleSettings.load()
    module.ai_dynamic_clients = True
    module.save()
    assert client.get("/.well-known/oauth-authorization-server").json()["registration_endpoint"] == \
        BASE + "/oauth/register"


def test_the_endpoint_points_an_app_without_a_token_to_sign_in(client):
    response = client.post("/mcp", data="{}", content_type="application/json")
    assert response.status_code == 401
    challenge = response["WWW-Authenticate"]
    assert challenge.startswith("Bearer ")
    assert f'resource_metadata="{BASE}/.well-known/oauth-protected-resource/mcp"' in challenge
    assert 'scope="ai.read"' in challenge


# The AI assistant permission

@pytest.mark.own_areas
def test_only_people_given_the_assistant_can_use_it(client, make_user, app):
    from apps.ai import people

    sam = make_user("sam", SURVEYORS)
    vic = make_user("vic", VIEWERS)
    boss = make_user("boss", "Administrators")
    assert people.refusal(sam).startswith("This person has not been given the AI assistant")
    assert people.refusal(boss) == ""  # administrators can use anything that is switched on
    client.force_login(sam)
    _verifier, challenge = pkce()
    response = ask(client, app, challenge)
    assert response.status_code == 403 and b"not been given the AI assistant" in response.content
    # By access area, one person at a time.
    area = AccessArea.objects.create(code="ai", name="AI", modules=["assistant"])
    area.members.add(sam)
    sam = type(sam).objects.get(pk=sam.pk)
    assert people.refusal(sam) == ""
    # Or by role, for everyone in it.
    assert people.refusal(vic) != ""
    module = ModuleSettings.load()
    module.ai_assistant_roles = [VIEWERS]
    module.save()
    assert people.refusal(type(vic).objects.get(pk=vic.pk)) == ""


def test_outside_users_and_closed_accounts_are_refused(client, make_user, sue, app):
    from apps.ai import people

    consultant = make_user("consultant", SURVEYORS)
    StaffProfile.objects.update_or_create(user=consultant, defaults={"is_external": True,
                                                                     "access_ends": date.today() + timedelta(30)})
    consultant = type(consultant).objects.get(pk=consultant.pk)
    assert people.refusal(consultant) == "The AI assistant is for council staff only."
    tokens = sign_in(client, sue, app)
    assert mcp(client, tokens["access_token"]).status_code == 200
    sue.is_active = False
    sue.save()
    response = mcp(client, tokens["access_token"])
    assert response.status_code == 403
    assert response.json()["error"]["message"] == "This PHAEMA account is closed."


def test_losing_the_permission_stops_tokens_at_once(client, sue, app, ai_area):
    tokens = sign_in(client, sue, app)
    ai_area.members.remove(sue)
    response = mcp(client, tokens["access_token"])
    assert response.status_code == 403
    assert 'error="insufficient_scope"' in response["WWW-Authenticate"]


# Signing in and agreeing

def test_the_whole_sign_in_then_tools_as_that_person(client, sue, app):
    client.force_login(sue)
    verifier, challenge = pkce()
    page = ask(client, app, challenge)
    assert page.status_code == 200
    assert "form-action 'self' http://localhost:33418" in page["Content-Security-Policy"]
    assert b"Claude Desktop" in page.content and b"localhost:33418" in page.content
    back = returned(agree(client, app, challenge))
    assert back["state"] == "xyz" and back["iss"] == BASE and back["code"].startswith("phaema_code_")
    client.logout()
    answer = client.post("/oauth/token", {"grant_type": "authorization_code", "code": back["code"],
                                          "redirect_uri": RETURN, "code_verifier": verifier,
                                          "client_id": app.client_id})
    assert answer.status_code == 200 and answer["Cache-Control"] == "no-store"
    tokens = answer.json()
    assert tokens["token_type"] == "Bearer" and tokens["expires_in"] == 3600 and tokens["scope"] == "ai.read"
    assert tokens["access_token"].startswith("phaema_at_") and tokens["refresh_token"].startswith("phaema_rt_")
    response = mcp(client, tokens["access_token"], "tools/call", {"name": "search_help", "arguments": {}})
    assert response.status_code == 200
    logged = ToolCall.objects.get()
    assert logged.user == sue and logged.via == ToolCall.Via.PHAEMA and logged.connection.app == app
    connection = Connection.objects.get()
    assert connection.last_used_at is not None
    assert tokens["access_token"] not in json.dumps(list(Connection.objects.values()), default=str)  # hashes only


def test_saying_no_returns_access_denied(client, sue, app):
    client.force_login(sue)
    _verifier, challenge = pkce()
    assert returned(agree(client, app, challenge, decision="deny"))["error"] == "access_denied"
    assert not SignInCode.objects.exists()


def test_an_unknown_app_or_return_address_is_never_sent_anywhere(client, sue, app):
    client.force_login(sue)
    _verifier, challenge = pkce()
    response = ask(client, app, challenge, client_id="phaema-app-unknown")
    assert response.status_code == 400 and "Location" not in response
    response = ask(client, app, challenge, redirect_uri="https://attacker.example/cb")
    assert response.status_code == 400 and "Location" not in response
    app.blocked = True
    app.save()
    assert ask(client, app, challenge).status_code == 400


def test_pkce_s256_and_the_assistant_address_are_required(client, sue, app):
    client.force_login(sue)
    _verifier, challenge = pkce()
    assert returned(ask(client, app, ""))["error"] == "invalid_request"
    assert returned(ask(client, app, challenge, code_challenge_method="plain"))["error"] == "invalid_request"
    assert returned(ask(client, app, challenge, response_type="token"))["error"] == "unsupported_response_type"
    assert returned(ask(client, app, challenge, resource="https://other.example/mcp"))["error"] == "invalid_target"


def test_signing_in_needs_a_signed_in_person(client, app):
    _verifier, challenge = pkce()
    response = ask(client, app, challenge)
    assert response.status_code == 302 and response["Location"].startswith("/login/?next=/oauth/authorize")


def test_unknown_scopes_are_dropped(client, sue, app):
    client.force_login(sue)
    _verifier, challenge = pkce()
    assert ask(client, app, challenge, scope="ai.read ai.write admin").context["fields"]["scope"] == "ai.read"


# Codes and tokens

def _code(client, sue, app):
    client.force_login(sue)
    verifier, challenge = pkce()
    code = returned(agree(client, app, challenge))["code"]
    client.logout()
    return code, verifier


def _swap(client, app, code, verifier, **extra):
    return client.post("/oauth/token", {"grant_type": "authorization_code", "code": code, "redirect_uri": RETURN,
                                        "code_verifier": verifier, "client_id": app.client_id, **extra})


def test_a_code_needs_the_right_verifier_and_return_address(client, sue, app):
    code, verifier = _code(client, sue, app)
    assert _swap(client, app, code, "x" * 50).json()["error"] == "invalid_grant"
    code, verifier = _code(client, sue, app)
    assert _swap(client, app, code, verifier, redirect_uri="http://localhost:1/other").json()["error"] == \
        "invalid_grant"
    code, verifier = _code(client, sue, app)
    assert _swap(client, app, code, verifier, resource="https://other.example/mcp").json()["error"] == \
        "invalid_target"


def test_a_code_works_once_and_using_it_twice_ends_the_sign_in(client, sue, app):
    code, verifier = _code(client, sue, app)
    first = _swap(client, app, code, verifier).json()
    assert mcp(client, first["access_token"]).status_code == 200
    again = _swap(client, app, code, verifier)
    assert again.status_code == 400 and again.json()["error"] == "invalid_grant"
    assert mcp(client, first["access_token"]).status_code == 401  # the first sign-in has been ended
    assert Connection.objects.get().revoked_reason == "sign-in code used twice"


def test_a_code_expires_after_a_few_minutes(client, sue, app):
    code, verifier = _code(client, sue, app)
    SignInCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert _swap(client, app, code, verifier).json()["error"] == "invalid_grant"


def test_a_code_is_only_for_the_app_it_was_given_to(client, sue, app):
    other = AiApp(name="Other", redirect_uris=[RETURN])
    other.new_client_id()
    other.save()
    code, verifier = _code(client, sue, app)
    assert _swap(client, app, code, verifier, client_id=other.client_id).json()["error"] == "invalid_grant"


def test_refreshing_gives_new_tokens_once_and_reuse_ends_the_sign_in(client, sue, app):
    first = sign_in(client, sue, app)
    response = client.post("/oauth/token", {"grant_type": "refresh_token", "refresh_token": first["refresh_token"],
                                            "client_id": app.client_id})
    second = response.json()
    assert response.status_code == 200 and second["access_token"] != first["access_token"]
    assert mcp(client, first["access_token"]).status_code == 401  # the old access token is replaced
    assert mcp(client, second["access_token"]).status_code == 200
    reused = client.post("/oauth/token", {"grant_type": "refresh_token", "refresh_token": first["refresh_token"],
                                          "client_id": app.client_id})
    assert reused.json()["error"] == "invalid_grant"
    assert mcp(client, second["access_token"]).status_code == 401  # someone else may hold a copy: ended
    assert Connection.objects.get().revoked_reason == "old refresh token used again"


def test_access_tokens_last_an_hour_and_the_sign_in_a_working_day(client, sue, app):
    tokens = sign_in(client, sue, app)
    connection = Connection.objects.get()
    assert timedelta(minutes=59) < connection.access_expires - timezone.now() <= timedelta(minutes=60)
    assert timedelta(hours=9, minutes=59) < connection.ends_at - timezone.now() <= timedelta(hours=10)
    Connection.objects.update(access_expires=timezone.now() - timedelta(seconds=1))
    assert mcp(client, tokens["access_token"]).status_code == 401
    Connection.objects.update(ends_at=timezone.now() - timedelta(seconds=1))
    refreshed = client.post("/oauth/token", {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"],
                                             "client_id": app.client_id})
    assert refreshed.json()["error"] == "invalid_grant"


def test_an_app_with_a_secret_must_send_it(client, sue):
    app = AiApp(name="Copilot: PHAEMA agent", redirect_uris=[RETURN])
    app.new_client_id()
    secret = app.new_secret()
    app.save()
    code, verifier = _code(client, sue, app)
    assert _swap(client, app, code, verifier).status_code == 401  # no secret
    assert _swap(client, app, code, verifier, client_secret="wrong").json()["error"] == "invalid_client"
    code, verifier = _code(client, sue, app)
    basic = base64.b64encode(f"{app.client_id}:{secret}".encode()).decode()
    response = client.post("/oauth/token", {"grant_type": "authorization_code", "code": code, "redirect_uri": RETURN,
                                            "code_verifier": verifier}, HTTP_AUTHORIZATION=f"Basic {basic}")
    assert response.status_code == 200, response.content
    code, verifier = _code(client, sue, app)
    assert _swap(client, app, code, verifier, client_secret=secret).status_code == 200


def test_only_two_grant_types(client, app):
    response = client.post("/oauth/token", {"grant_type": "client_credentials", "client_id": app.client_id})
    assert response.json()["error"] == "unsupported_grant_type"


def test_revoking_a_token_ends_the_sign_in(client, sue, app):
    tokens = sign_in(client, sue, app)
    response = client.post("/oauth/revoke", {"token": tokens["refresh_token"], "client_id": app.client_id})
    assert response.status_code == 200
    assert mcp(client, tokens["access_token"]).status_code == 401
    assert client.post("/oauth/revoke", {"token": "unknown", "client_id": app.client_id}).status_code == 200


def test_blocking_an_app_stops_its_sign_ins(client, sue, app):
    tokens = sign_in(client, sue, app)
    app.blocked = True
    app.save()
    assert mcp(client, tokens["access_token"]).status_code == 401


# Apps that register themselves

def _register(client, **body):
    return client.post("/oauth/register", data=json.dumps({"client_name": "MCP Inspector", "redirect_uris": [RETURN],
                                                           **body}), content_type="application/json")


def test_apps_register_themselves_only_when_allowed(client, sue):
    assert _register(client).status_code == 403
    module = ModuleSettings.load()
    module.ai_dynamic_clients = True
    module.save()
    response = _register(client)
    assert response.status_code == 201
    found = response.json()
    assert found["token_endpoint_auth_method"] == "none" and found["redirect_uris"] == [RETURN]
    app = AiApp.objects.get(client_id=found["client_id"])
    assert app.added == AiApp.Added.ITSELF and not app.confidential
    tokens = sign_in(client, sue, app)
    assert mcp(client, tokens["access_token"]).status_code == 200


def test_the_agree_page_warns_about_apps_that_registered_themselves(client, sue):
    app = AiApp(name="Looks Official", redirect_uris=[RETURN], added=AiApp.Added.ITSELF)
    app.new_client_id()
    app.save()
    client.force_login(sue)
    _verifier, challenge = pkce()
    assert b"registered itself" in ask(client, app, challenge).content


@pytest.mark.parametrize("body", [{"redirect_uris": ["http://phaema.attacker.example/cb"]},
                                  {"redirect_uris": ["https://ok.example/cb#frag"]},
                                  {"redirect_uris": []},
                                  {"redirect_uris": "https://ok.example/cb"},
                                  {"token_endpoint_auth_method": "client_secret_basic"},
                                  {"grant_types": ["client_credentials"]}])
def test_registration_checks_what_it_is_given(client, body):
    module = ModuleSettings.load()
    module.ai_dynamic_clients = True
    module.save()
    assert _register(client, **body).status_code == 400
    assert not AiApp.objects.exists()


def test_registration_is_limited_per_address(client):
    module = ModuleSettings.load()
    module.ai_dynamic_clients = True
    module.save()
    codes = [_register(client).status_code for _ in range(12)]
    assert codes[:10] == [201] * 10 and codes[10:] == [429, 429]


@pytest.mark.parametrize("uri, ok", [("https://global.consent.azure-apim.net/redirect", True),
                                     ("http://localhost:6274/oauth/callback", True),
                                     ("http://127.0.0.1:8080/cb", True), ("http://[::1]:8080/cb", True),
                                     ("http://example.com/cb", False), ("javascript:alert(1)", False),
                                     ("https://user:pw@example.com/cb", False), ("myapp://cb", False)])
def test_return_addresses(uri, ok):
    assert oauth.redirect_uri_allowed(uri) is ok


# API tokens are for testing only now

def test_api_tokens_are_refused_unless_the_testing_setting_allows_them(client, settings, sue):
    token = ApiToken(name="AI", user=sue, resources=["assistant"], expires_on=date.today() + timedelta(days=5))
    key = token.issue()
    token.save()
    assert mcp(client, key).status_code == 401
    settings.PHAEMA_AI_API_TOKENS = True
    assert mcp(client, key).status_code == 200


def test_a_refresh_token_is_not_an_access_token(client, sue, app):
    tokens = sign_in(client, sue, app)
    assert mcp(client, tokens["refresh_token"]).status_code == 401


# Each person's list

def test_people_see_and_end_their_own_sign_ins(client, make_user, sue, app):
    tokens = sign_in(client, sue, app)
    client.force_login(sue)
    page = client.get("/account/ai-assistant/")
    assert page.status_code == 200 and b"Claude Desktop" in page.content
    other = make_user("other", SURVEYORS)
    theirs = sign_in(client, other, app)
    client.force_login(sue)
    not_mine = Connection.objects.get(user=other)
    assert client.post("/account/ai-assistant/", {"connection": not_mine.pk}).status_code == 404
    mine = Connection.objects.get(user=sue)
    assert client.post("/account/ai-assistant/", {"connection": mine.pk}).status_code == 302
    assert mcp(client, tokens["access_token"]).status_code == 401
    assert mcp(client, theirs["access_token"]).status_code == 200


def test_the_account_menu_links_the_page_only_for_people_with_the_assistant(client, make_user, sue):
    client.force_login(sue)
    assert b'href="/account/ai-assistant/"' in client.get("/").content
    vic = make_user("vic", VIEWERS)
    vic.access_areas.clear()  # the tests put new people in every area, the AI one included
    client.force_login(vic)
    assert b'href="/account/ai-assistant/"' not in client.get("/").content


def test_housekeeping_removes_old_codes_and_sign_ins(client, sue, app):
    sign_in(client, sue, app)
    oauth.housekeeping(now=timezone.now() + timedelta(days=31))
    assert not SignInCode.objects.exists() and not Connection.objects.exists()


# Administrators

def test_adding_an_app_shows_its_secret_once(client, make_user):
    boss = make_user("boss", "Administrators", is_staff=True)
    client.force_login(boss)
    response = client.post("/admin/ai/aiapp/add/", {"name": "Copilot", "redirect_uris":
                                                    "https://global.consent.azure-apim.net/redirect",
                                                    "with_secret": "on"})
    assert response.status_code == 200, response.content
    app = AiApp.objects.get()
    assert app.confidential and app.added_by == boss
    secret = response.context["secret"]
    assert app.secret_matches(secret) and secret.encode() in response.content
    assert app.secret_hash != secret and "no-store" in response["Cache-Control"]
    assert client.post("/admin/ai/aiapp/add/", {"name": "Bad", "redirect_uris": "http://example.com/cb"}) \
        .context["adminform"].form.errors


# Microsoft Entra ID

@pytest.fixture
def entra_on(settings, monkeypatch, sue):
    settings.PHAEMA_SSO_ISSUER = TENANT
    settings.PHAEMA_SSO_CLIENT_ID = "phaema-sso-client"
    settings.PHAEMA_SSO_CLIENT_SECRET = "secret"
    settings.PHAEMA_AI_ENTRA_AUDIENCES = [AUDIENCE]
    module = ModuleSettings.load()
    module.sso_enabled = True
    module.save()
    monkeypatch.setattr(sso, "discovery", lambda: {"issuer": TENANT, "jwks_uri": TENANT + "/keys"})
    monkeypatch.setattr(entra, "_signing_key", lambda token: KEY.public_key())
    SsoIdentity.objects.create(user=sue, issuer=TENANT, subject="id-token-sub", object_id="oid-sue")


def entra_token(**claims):
    now = int(time.time())
    body = {"iss": TENANT, "aud": AUDIENCE, "iat": now, "exp": now + 3600, "oid": "oid-sue", "scp": "ai.read",
            "sub": "access-token-sub", **claims}
    return jwt.encode({k: v for k, v in body.items() if v is not None}, KEY, algorithm="RS256")


def test_entra_tokens_act_as_the_linked_person(client, entra_on, sue):
    assert client.get("/.well-known/oauth-protected-resource/mcp").json()["authorization_servers"] == [BASE, TENANT]
    response = mcp(client, entra_token(), "tools/call", {"name": "search_help", "arguments": {}})
    assert response.status_code == 200, response.content
    logged = ToolCall.objects.get()
    assert logged.user == sue and logged.via == ToolCall.Via.ENTRA


@pytest.mark.parametrize("claims, message", [
    ({"scp": None, "roles": ["Everything"]}, "App-only tokens are not accepted"),
    ({"scp": "User.Read"}, "does not include the ai.read scope"),
    ({"aud": "someone-else"}, "could not be checked"),
    ({"iss": "https://login.microsoftonline.com/other-tenant/v2.0"}, "could not be checked"),
    ({"exp": int(time.time()) - 600}, "could not be checked"),
    ({"oid": "oid-unlinked"}, "No PHAEMA account is linked"),
])
def test_entra_tokens_are_checked(client, entra_on, claims, message):
    response = mcp(client, entra_token(**claims))
    assert response.status_code == 401
    assert message in response.json()["error"]["message"]
    assert not ToolCall.objects.exists()


def test_entra_tokens_signed_by_another_key_are_refused(client, entra_on):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = int(time.time())
    forged = jwt.encode({"iss": TENANT, "aud": AUDIENCE, "iat": now, "exp": now + 60, "oid": "oid-sue",
                         "scp": "ai.read"}, other, algorithm="RS256")
    assert mcp(client, forged).status_code == 401


def test_entra_tokens_need_single_sign_on_on_and_an_audience(client, settings, entra_on):
    module = ModuleSettings.load()
    module.sso_enabled = False
    module.save()
    assert mcp(client, entra_token()).status_code == 401
    module.sso_enabled = True
    module.save()
    settings.PHAEMA_AI_ENTRA_AUDIENCES = []
    assert mcp(client, entra_token()).status_code == 401


def test_entra_tokens_still_need_the_permission(client, entra_on, sue, ai_area):
    ai_area.members.remove(sue)
    assert mcp(client, entra_token()).status_code == 403


def test_council_sign_in_notes_the_entra_object_id(db, settings, make_user):
    settings.PHAEMA_SSO_ISSUER = TENANT
    user = make_user("pat", SURVEYORS, email="pat@council.example")
    sso.find_user({"iss": TENANT, "sub": "abc", "email": "pat@council.example", "oid": "oid-pat"})
    assert SsoIdentity.objects.get(user=user).object_id == "oid-pat"
