# SPDX-License-Identifier: AGPL-3.0-or-later
"""The /mcp endpoint. Off unless the installation sets PHAEMA_AI_ASSISTANT and an administrator turns the AI
assistant on in Module settings. Every request carries a bearer token for one person:

- a PHAEMA access token, from the person signing in to PHAEMA and agreeing (oauth.py);
- a Microsoft Entra ID access token, for Microsoft 365 Copilot (entra.py);
- for testing only, and only with PHAEMA_AI_API_TOKENS, an API token with the "AI assistant" part ticked.

The person is then checked (people.refusal) on every request. A browser's signed-in session is never accepted
here, so another website cannot use it."""
import json
from dataclasses import dataclass
from urllib.parse import urlsplit

from django.conf import settings
from django.http import Http404, HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from rest_framework import exceptions

from . import entra, mcp, oauth, people
from .models import ToolCall


@dataclass
class Caller:
    user: object
    via: str
    token: object = None  # an ApiToken (testing)
    connection: object = None  # a Connection (PHAEMA sign-in)


def _origin_allowed(request):
    """Browsers send Origin; server-to-server clients (Copilot Studio, Claude Desktop's bridge) do not. A browser
    page on another site must not reach the endpoint (the MCP specification's guard against DNS rebinding)."""
    origin = request.META.get("HTTP_ORIGIN")
    if not origin:
        return True
    base = urlsplit(settings.PHAEMA_BASE_URL)
    allowed = {f"{base.scheme}://{base.netloc}"} | {o.rstrip("/") for o in settings.PHAEMA_AI_ALLOWED_ORIGINS}
    return origin.rstrip("/") in allowed


def _challenge(error=None, description=None):
    """The WWW-Authenticate header that tells an AI app where to sign in (RFC 9728 and RFC 6750)."""
    parts = [f'resource_metadata="{oauth.resource_metadata_url()}"', f'scope="{oauth.DEFAULT_SCOPE}"']
    if error:
        parts.append(f'error="{error}"')
    if description:
        parts.append('error_description="{}"'.format(description.replace('"', "'")))
    return "Bearer " + ", ".join(parts)


def _refuse(status, message, error=None):
    response = JsonResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32001, "message": message}},
                            status=status)
    if status == 401:
        response["WWW-Authenticate"] = _challenge(error, message if error else None)
    elif status == 403 and error:
        response["WWW-Authenticate"] = _challenge(error, message)
    return response


def _api_token(key, request):
    from apps.core.api_auth import ApiTokenAuthentication
    from apps.core.models import ApiToken

    if not settings.PHAEMA_AI_API_TOKENS:
        return None, _refuse(401, "API tokens are not accepted by the AI assistant here. Sign in as yourself.",
                             "invalid_token")
    try:
        user, token = ApiTokenAuthentication().authenticate_key(key, request)
    except exceptions.AuthenticationFailed as problem:
        return None, _refuse(401, str(problem.detail), "invalid_token")
    if not token.allows(ApiToken.ASSISTANT):
        return None, _refuse(403, "This API token is not for the AI assistant.")
    return Caller(user, ToolCall.Via.API_TOKEN, token=token), None


def _sign_in(request):
    """Who this request acts for, or the refusal to send."""
    from apps.core.throttle import client_ip

    parts = request.META.get("HTTP_AUTHORIZATION", "").split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None, _refuse(401, "Sign in to use PHAEMA's AI assistant.")
    key = parts[1]
    if key.startswith(oauth.ACCESS_PREFIX):
        connection = oauth.connection_for(key)
        if connection is None:
            return None, _refuse(401, "This sign-in has expired or ended. Sign in again.", "invalid_token")
        now = timezone.now()
        if connection.last_used_at is None or (now - connection.last_used_at).total_seconds() > 60:
            connection.last_used_at, connection.last_used_from = now, client_ip(request)[:45]
            connection.save(update_fields=["last_used_at", "last_used_from"])
        caller = Caller(connection.user, ToolCall.Via.PHAEMA, connection=connection)
    elif entra.looks_like_jwt(key):
        try:
            caller = Caller(entra.user_for(key), ToolCall.Via.ENTRA)
        except entra.EntraRefused as problem:
            return None, _refuse(401, str(problem), "invalid_token")
    elif key.startswith("phaema_"):
        caller, refusal = _api_token(key, request)
        if refusal:
            return None, refusal
    else:
        return None, _refuse(401, "This is not a PHAEMA sign-in.", "invalid_token")
    problem = people.refusal(caller.user)
    if problem:
        return None, _refuse(403, problem, "insufficient_scope")
    return caller, None


@csrf_exempt
def endpoint(request):
    if not people.enabled():
        raise Http404
    if request.method != "POST":
        response = HttpResponse(status=405)  # no event stream: every reply comes back with its request
        response["Allow"] = "POST"
        return response
    if not _origin_allowed(request):
        return _refuse(403, "Requests from this website are not allowed.")
    version = request.META.get("HTTP_MCP_PROTOCOL_VERSION")
    if version and version not in mcp.PROTOCOL_VERSIONS:
        return _refuse(400, f"PHAEMA does not support MCP version {version}.")
    caller, refusal = _sign_in(request)
    if refusal:
        return refusal
    try:
        message = json.loads(request.body or b"")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse(mcp.error(None, mcp.PARSE_ERROR, "The request is not valid JSON."), status=400)
    if isinstance(message, list):
        return JsonResponse(mcp.error(None, mcp.INVALID_REQUEST, "Send one request at a time."), status=400)
    answer = mcp.handle(message, caller)
    if answer is None:
        return HttpResponse(status=202)
    return JsonResponse(answer, json_dumps_params={"ensure_ascii": False})
