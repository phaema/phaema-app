# SPDX-License-Identifier: AGPL-3.0-or-later
"""Addresses for signing in to the AI assistant (see oauth.py), and each person's list of their AI sign-ins.

All of them answer 404 while the AI assistant is off, so a PHAEMA without it shows nothing new."""
import base64
import binascii
import json
import time
from functools import wraps
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.core.throttle import client_ip, security_log

from . import oauth, people
from .models import AiApp, Connection

REGISTRATIONS_PER_HOUR = 10  # per network address
TOKEN_REQUESTS_PER_MINUTE = 60  # per network address


def _switched_on(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not people.enabled():
            raise Http404
        return view(request, *args, **kwargs)

    return wrapped


def _json(body, status=200):
    response = JsonResponse(body, status=status)
    response["Cache-Control"] = "no-store"
    response["Pragma"] = "no-cache"
    return response


def _too_many(request, kind, most, seconds):
    key = f"ai-{kind}:{client_ip(request)}:{int(time.time() // seconds)}"
    if cache.add(key, 1, timeout=seconds + 60):
        return False
    try:
        return cache.incr(key) > most
    except ValueError:
        return False


# Metadata (public, read by AI apps before signing in)

@_switched_on
def protected_resource(request):
    response = _json(oauth.protected_resource_metadata())
    response["Access-Control-Allow-Origin"] = "*"  # public, and read by browser-based tools such as the Inspector
    return response


@_switched_on
def authorization_server(request):
    response = _json(oauth.authorization_server_metadata())
    response["Access-Control-Allow-Origin"] = "*"
    return response


# Signing in and agreeing

def _authorize_error(request, message, status=400):
    return render(request, "ai/authorize_problem.html", {"message": message}, status=status)


def _consent_page(request, context, redirect_uri):
    """The agree page. Its form returns the person to the app's address, which the page's policy must allow."""
    from apps.core.security_headers import _policy

    response = render(request, "ai/authorize.html", context)
    parts = urlsplit(redirect_uri)
    if getattr(settings, "PHAEMA_CSP_ENABLED", True):
        # Set here, so the usual policy (which would block the return) is not added. Report-only stays report-only.
        policy = _policy(request.csp_nonce, (f"{parts.scheme}://{parts.netloc}",))
        response["Content-Security-Policy"] = policy
        if getattr(settings, "PHAEMA_CSP_REPORT_ONLY", False):
            del response["Content-Security-Policy"]
            response["Content-Security-Policy-Report-Only"] = policy
    response["Cache-Control"] = "no-store"
    return response


@_switched_on
@login_required
@require_http_methods(["GET", "POST"])
def authorize(request):
    data = request.GET if request.method == "GET" else request.POST
    app = oauth.app_for(data.get("client_id"))
    redirect_uri = data.get("redirect_uri", "")
    # Until the app and its return address are known to be right, problems are shown here, never sent onwards.
    if app is None:
        return _authorize_error(request, "This AI app is not known to PHAEMA, or an administrator has blocked it.")
    if not redirect_uri or redirect_uri not in (app.redirect_uris or []):
        return _authorize_error(request, "This AI app asked to return you to an address PHAEMA does not have for it.")
    state = data.get("state")

    def back(**values):
        return redirect(oauth.return_address(redirect_uri, state=state, iss=oauth.base(), **values))

    if data.get("response_type") != "code":
        return back(error="unsupported_response_type", error_description="Only response_type=code is supported.")
    challenge = data.get("code_challenge", "")
    if data.get("code_challenge_method") != "S256" or not 43 <= len(challenge) <= 128:
        return back(error="invalid_request", error_description="PKCE with code_challenge_method=S256 is required.")
    asked_resource = data.get("resource") or oauth.resource()
    if not oauth.same_resource(asked_resource):
        return back(error="invalid_target", error_description="PHAEMA signs in only to its AI assistant.")
    problem = people.refusal(request.user)
    if problem:
        return _authorize_error(request, problem, status=403)
    scope = oauth.granted_scope(data.get("scope"))
    if request.method == "POST":
        if request.POST.get("decision") != "allow":
            return back(error="access_denied", error_description="The person did not agree.")
        code = oauth.issue_code(app, request.user, redirect_uri, challenge, scope, oauth.resource())
        return back(code=code)
    hours = settings.PHAEMA_AI_SESSION_HOURS
    context = {"app": app, "redirect_host": urlsplit(redirect_uri).netloc, "scopes": [oauth.SCOPES[s] for s in
               scope.split()], "hours": hours, "fields": {
                   "client_id": app.client_id, "redirect_uri": redirect_uri, "state": state or "",
                   "response_type": "code", "code_challenge": challenge, "code_challenge_method": "S256",
                   "scope": scope, "resource": oauth.resource()}}
    return _consent_page(request, context, redirect_uri)


# The app's side: tokens, registration, revocation

def _client(request):
    """The app making a token or revocation request: client_secret_basic, client_secret_post, or a public app
    (client_id only). An app with a secret must always send it."""
    header = request.META.get("HTTP_AUTHORIZATION", "")
    client_id, secret = request.POST.get("client_id"), request.POST.get("client_secret")
    if header.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(header[6:].strip(), validate=True).decode("utf-8")
            client_id, _sep, secret = decoded.partition(":")
            client_id, secret = unquote(client_id), unquote(secret)
        except (binascii.Error, UnicodeDecodeError, ValueError) as err:
            raise oauth.OAuthError("invalid_client", "The app's credentials could not be read.", 401) from err
    app = oauth.app_for(client_id)
    if app is None:
        raise oauth.OAuthError("invalid_client", "This AI app is not known to PHAEMA.", 401)
    if app.confidential and not app.secret_matches(secret or ""):
        security_log.warning("AI assistant: wrong client secret for app %s from %s", app.pk, client_ip(request))
        raise oauth.OAuthError("invalid_client", "The app's secret is wrong.", 401)
    return app


@csrf_exempt
@_switched_on
@require_http_methods(["POST"])
def token(request):
    if _too_many(request, "token", TOKEN_REQUESTS_PER_MINUTE, 60):
        return _json({"error": "slow_down", "error_description": "Too many requests. Try again shortly."}, 429)
    try:
        app = _client(request)
        grant = request.POST.get("grant_type")
        if grant == "authorization_code":
            body = oauth.swap_code(app, request.POST.get("code"), request.POST.get("redirect_uri", ""),
                                   request.POST.get("code_verifier"), request.POST.get("resource"))
        elif grant == "refresh_token":
            body = oauth.refresh(app, request.POST.get("refresh_token"), request.POST.get("resource"))
        else:
            raise oauth.OAuthError("unsupported_grant_type", "Use authorization_code or refresh_token.")
    except oauth.OAuthError as problem:
        response = _json(problem.body(), problem.status)
        if problem.status == 401:
            response["WWW-Authenticate"] = 'Basic realm="phaema-ai"'
        return response
    return _json(body)


@csrf_exempt
@_switched_on
@require_http_methods(["POST"])
def revoke(request):
    try:
        app = _client(request)
    except oauth.OAuthError as problem:
        return _json(problem.body(), problem.status)
    oauth.revoke(app, request.POST.get("token"))
    return _json({})


@csrf_exempt
@_switched_on
@require_http_methods(["POST"])
def register(request):
    """Dynamic client registration (RFC 7591), only when an administrator allows it. Apps registered this way are
    public (no secret) and must use PKCE; each person still signs in and agrees before the app can do anything."""
    from apps.core.models import ModuleSettings

    if not ModuleSettings.load().ai_dynamic_clients:
        return _json({"error": "access_denied", "error_description": "Ask a PHAEMA administrator to add this app."},
                     403)
    if _too_many(request, "register", REGISTRATIONS_PER_HOUR, 3600):
        return _json({"error": "slow_down", "error_description": "Too many apps registered. Try again later."}, 429)
    try:
        asked = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        asked = None
    if not isinstance(asked, dict):
        return _json({"error": "invalid_client_metadata", "error_description": "Send the app's details as JSON."},
                     400)
    uris = asked.get("redirect_uris")
    if (not isinstance(uris, list) or not 1 <= len(uris) <= 5
            or not all(oauth.redirect_uri_allowed(u) for u in uris)):
        return _json({"error": "invalid_redirect_uri", "error_description": "Give one to five return addresses, "
                      "each https:// or http:// to this computer (localhost)."}, 400)
    method = asked.get("token_endpoint_auth_method", "none")
    if method != "none":
        return _json({"error": "invalid_client_metadata", "error_description": "Apps that register themselves "
                      "use PKCE without a secret (token_endpoint_auth_method none)."}, 400)
    for listed in ("grant_types", "response_types"):
        if listed in asked and not isinstance(asked[listed], list):
            return _json({"error": "invalid_client_metadata", "error_description": f"{listed} must be a list."}, 400)
    if set(asked.get("grant_types") or []) - {"authorization_code", "refresh_token"} \
            or set(asked.get("response_types") or []) - {"code"}:
        return _json({"error": "invalid_client_metadata", "error_description": "Only the authorization code and "
                      "refresh token grants are supported."}, 400)
    name = " ".join(str(asked.get("client_name") or "").split())[:60] or "AI app"
    app = AiApp(name=name, redirect_uris=list(uris), added=AiApp.Added.ITSELF, added_from=client_ip(request)[:45])
    app.new_client_id()
    app.save()
    security_log.info("AI assistant: app %r registered itself from %s", name, client_ip(request))
    return _json({"client_id": app.client_id, "client_id_issued_at": int(app.added_at.timestamp()),
                  "client_name": app.name, "redirect_uris": app.redirect_uris, "token_endpoint_auth_method": "none",
                  "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"]}, 201)


# The person's own list

@_switched_on
@login_required
@require_http_methods(["GET", "POST"])
def my_connections(request):
    if request.method == "POST":
        connection = get_object_or_404(Connection, pk=request.POST.get("connection"), user=request.user)
        connection.end(by=request.user, reason="ended by the person")
        messages.success(request, f"{connection.app} can no longer use the AI assistant as you.")
        return redirect("ai-connections")
    now = timezone.now()
    live = [c for c in Connection.objects.filter(user=request.user, revoked_at__isnull=True, ends_at__gt=now)
            .select_related("app") if not c.app.blocked]
    return render(request, "ai/connections.html", {"connections": live, "refusal": people.refusal(request.user)})
