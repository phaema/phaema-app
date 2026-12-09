# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sign-in per person for the AI assistant: PHAEMA as an OAuth 2.1 authorisation server, as the MCP specification
asks of an MCP server reached over HTTP.

- The AI app finds PHAEMA's sign-in addresses from the protected resource metadata (RFC 9728) and the authorisation
  server metadata (RFC 8414).
- The person signs in to PHAEMA as usual (password and two-step code, or the council's own sign-in) and agrees to
  let that app use the AI assistant as them. The app gets a one-time code (authorisation code flow), which it can
  only swap for tokens with the secret it made at the start (PKCE, S256 only).
- An access token lasts an hour. A refresh token renews it, once only (each use gives a new one), until the sign-in
  ends: PHAEMA_AI_SESSION_HOURS after the person agreed. Tokens are tied to PHAEMA's /mcp address (RFC 8707).
- Codes and tokens are random strings, and only their hashes are stored.

Nothing here gives more than the person already has: every MCP request checks the person again (people.refusal)
and every tool applies their role and access areas.
"""
import base64
import hashlib
import ipaddress
import secrets
from datetime import timedelta
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from .models import AiApp, Connection, SignInCode, digest

SCOPES = {"ai.read": "Read the records you can see, through the AI assistant's tools"}
DEFAULT_SCOPE = "ai.read"
CODE_MINUTES = 5
ACCESS_MINUTES = 60
ACCESS_PREFIX = "phaema_at_"
REFRESH_PREFIX = "phaema_rt_"


class OAuthError(Exception):
    """An OAuth error answer: error code (RFC 6749) and a description safe to show."""

    def __init__(self, error, description, status=400):
        super().__init__(description)
        self.error, self.description, self.status = error, description, status

    def body(self):
        return {"error": self.error, "error_description": self.description}


# Addresses

def base():
    return settings.PHAEMA_BASE_URL.rstrip("/")


def resource():
    """The MCP server's own address: what every PHAEMA access token is for."""
    return base() + reverse("mcp")


def resource_metadata_url():
    return base() + "/.well-known/oauth-protected-resource/mcp"


def same_resource(value):
    return value.rstrip("/") == resource().rstrip("/")


def protected_resource_metadata():
    from . import entra

    servers = [base()]
    if entra.accepted():
        servers.append(entra.issuer())
    return {"resource": resource(), "authorization_servers": servers, "scopes_supported": sorted(SCOPES),
            "bearer_methods_supported": ["header"], "resource_name": "PHAEMA",
            "resource_documentation": base() + "/help/"}


def authorization_server_metadata():
    from apps.core.models import ModuleSettings

    found = {
        "issuer": base(),
        "authorization_endpoint": base() + reverse("ai-authorize"),
        "token_endpoint": base() + reverse("ai-token"),
        "revocation_endpoint": base() + reverse("ai-revoke"),
        "response_types_supported": ["code"],
        "response_modes_supported": ["query"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none", "client_secret_basic", "client_secret_post"],
        "revocation_endpoint_auth_methods_supported": ["none", "client_secret_basic", "client_secret_post"],
        "scopes_supported": sorted(SCOPES),
        "authorization_response_iss_parameter_supported": True,
        "service_documentation": base() + "/help/",
    }
    if ModuleSettings.load().ai_dynamic_clients:
        found["registration_endpoint"] = base() + reverse("ai-register")
    return found


# Apps and their return addresses

def redirect_uri_allowed(uri):
    """https anywhere, or http only to this computer (a program on the person's own machine, RFC 8252). No
    fragments, and no user names or passwords in the address."""
    if not isinstance(uri, str) or len(uri) > 2000 or "#" in uri:
        return False
    parts = urlsplit(uri)
    if not parts.hostname or parts.username or parts.password:
        return False
    if parts.scheme == "https":
        return True
    if parts.scheme != "http":
        return False
    if parts.hostname == "localhost":
        return True
    try:
        return ipaddress.ip_address(parts.hostname).is_loopback
    except ValueError:
        return False


def app_for(client_id):
    if not isinstance(client_id, str) or not client_id:
        return None
    return AiApp.objects.filter(client_id=client_id, blocked=False).first()


def granted_scope(asked):
    """The scopes PHAEMA gives: those asked for that it offers, or the default when none are asked for."""
    wanted = [s for s in str(asked or "").split() if s in SCOPES]
    return " ".join(sorted(set(wanted))) or DEFAULT_SCOPE


def pkce_ok(verifier, challenge):
    if not isinstance(verifier, str) or not 43 <= len(verifier) <= 128:
        return False
    made = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii", "ignore")).digest()).decode().rstrip("=")
    return secrets.compare_digest(made, challenge)


def return_address(redirect_uri, **values):
    joiner = "&" if urlsplit(redirect_uri).query else "?"
    return redirect_uri + joiner + urlencode({k: v for k, v in values.items() if v is not None})


# Codes and tokens

def issue_code(app, user, redirect_uri, challenge, scope, resource_):
    code = "phaema_code_" + secrets.token_urlsafe(32)
    SignInCode.objects.create(code_hash=digest(code), app=app, user=user, redirect_uri=redirect_uri,
                              challenge=challenge, scope=scope, resource=resource_,
                              expires_at=timezone.now() + timedelta(minutes=CODE_MINUTES))
    return code


def _token_reply(connection, access, refresh):
    return {"access_token": access, "token_type": "Bearer", "expires_in": ACCESS_MINUTES * 60,
            "refresh_token": refresh, "scope": connection.scope}


def _new_tokens(connection):
    access, refresh = ACCESS_PREFIX + secrets.token_urlsafe(32), REFRESH_PREFIX + secrets.token_urlsafe(32)
    now = timezone.now()
    connection.access_hash = digest(access)
    connection.access_expires = min(now + timedelta(minutes=ACCESS_MINUTES), connection.ends_at)
    if connection.refresh_hash:
        connection.previous_refresh_hash = connection.refresh_hash
    connection.refresh_hash = digest(refresh)
    return access, refresh


def _check_person(user):
    from . import people

    problem = people.refusal(user)
    if problem:
        raise OAuthError("invalid_grant", problem)


def _committed(work, *args):
    """Run work in a transaction and keep what it recorded (a code marked used, a connection ended) even when the
    answer is an error: the error is raised only after the transaction is saved."""
    with transaction.atomic():
        try:
            return work(*args)
        except OAuthError as problem:
            failure = problem
    raise failure


def swap_code(app, code, redirect_uri, verifier, resource_=None):
    """authorization_code grant: the one-time code, the same return address and the PKCE verifier, for tokens."""
    return _committed(_swap_code, app, code, redirect_uri, verifier, resource_)


def _swap_code(app, code, redirect_uri, verifier, resource_):
    found = (SignInCode.objects.select_for_update().select_related("user", "app")
             .filter(code_hash=digest(code or "")).first())
    if found is None or found.app_id != app.pk:
        raise OAuthError("invalid_grant", "The sign-in code is not valid for this app.")
    if found.used_at is not None:
        # Used twice: someone may have copied it. End whatever the first use started (RFC 6749, 4.1.2).
        if found.connection_id:
            Connection.objects.get(pk=found.connection_id).end(reason="sign-in code used twice")
        raise OAuthError("invalid_grant", "The sign-in code has already been used.")
    found.used_at = timezone.now()
    found.save(update_fields=["used_at"])
    if found.expires_at < timezone.now():
        raise OAuthError("invalid_grant", "The sign-in code has expired. Sign in again.")
    if redirect_uri != found.redirect_uri:
        raise OAuthError("invalid_grant", "The return address does not match the one the sign-in started with.")
    if not pkce_ok(verifier, found.challenge):
        raise OAuthError("invalid_grant", "The code verifier does not match.")
    if resource_ and not same_resource(resource_):
        raise OAuthError("invalid_target", "PHAEMA's tokens are only for its AI assistant at " + resource() + ".")
    _check_person(found.user)
    now = timezone.now()
    connection = Connection(user=found.user, app=app, scope=found.scope, resource=found.resource,
                            ends_at=now + timedelta(hours=settings.PHAEMA_AI_SESSION_HOURS))
    access, refresh = _new_tokens(connection)
    connection.save()
    found.connection = connection
    found.save(update_fields=["connection"])
    return _token_reply(connection, access, refresh)


def refresh(app, refresh_token, resource_=None):
    """refresh_token grant: a new access token and a new refresh token; the old refresh token stops working."""
    return _committed(_refresh, app, refresh_token, resource_)


def _refresh(app, refresh_token, resource_):
    token_hash = digest(refresh_token or "")
    connection = (Connection.objects.select_for_update().select_related("user", "app")
                  .filter(refresh_hash=token_hash).first())
    if connection is None:
        reused = Connection.objects.filter(previous_refresh_hash=token_hash).exclude(previous_refresh_hash="").first()
        if reused is not None:
            reused.end(reason="old refresh token used again")  # a copy of the token is in someone else's hands
        raise OAuthError("invalid_grant", "The refresh token is not valid. Sign in again.")
    if connection.app_id != app.pk:
        raise OAuthError("invalid_grant", "The refresh token is not valid for this app.")
    if not connection.is_live():
        raise OAuthError("invalid_grant", "This sign-in has ended. Sign in again.")
    if resource_ and not same_resource(resource_):
        raise OAuthError("invalid_target", "PHAEMA's tokens are only for its AI assistant at " + resource() + ".")
    _check_person(connection.user)
    access, refresh_ = _new_tokens(connection)
    connection.save(update_fields=["access_hash", "access_expires", "refresh_hash", "previous_refresh_hash"])
    return _token_reply(connection, access, refresh_)


def revoke(app, token):
    """RFC 7009: end the connection a token belongs to. Unknown tokens are not an error."""
    token_hash = digest(token or "")
    connection = Connection.objects.filter(app=app).filter(
        access_hash=token_hash).first() or Connection.objects.filter(app=app, refresh_hash=token_hash).first()
    if connection is not None:
        connection.end(by=connection.user, reason="ended by the app")


def connection_for(access_token):
    """The live connection an access token belongs to, or None."""
    if not isinstance(access_token, str) or not access_token.startswith(ACCESS_PREFIX):
        return None
    connection = (Connection.objects.select_related("user", "app")
                  .filter(access_hash=digest(access_token)).first())
    if connection is None or not connection.is_live() or connection.access_expires <= timezone.now():
        return None
    if not same_resource(connection.resource or resource()):
        return None
    return connection


def housekeeping(now=None):
    """Remove used and expired codes, and connections that ended more than 30 days ago."""
    from django.db.models import Q

    now = now or timezone.now()
    SignInCode.objects.filter(expires_at__lt=now - timedelta(days=1)).delete()
    Connection.objects.filter(Q(ends_at__lt=now - timedelta(days=30))
                              | Q(revoked_at__lt=now - timedelta(days=30))).delete()
