# SPDX-License-Identifier: AGPL-3.0-or-later
"""The /mcp endpoint. Off unless the installation sets PHAEMA_AI_ASSISTANT; then it answers only API tokens that
have the "AI assistant" part ticked, acting for a council member of staff with a role. A browser's signed-in
session is never accepted here, so another website cannot use it."""
import json
from urllib.parse import urlsplit

from django.conf import settings
from django.http import Http404, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework import exceptions

from . import mcp

REALM = 'Bearer realm="phaema-mcp"'


def _origin_allowed(request):
    """Browsers send Origin; server-to-server clients (Copilot Studio, Claude Desktop's bridge) do not. A browser
    page on another site must not reach the endpoint (the MCP specification's guard against DNS rebinding)."""
    origin = request.META.get("HTTP_ORIGIN")
    if not origin:
        return True
    base = urlsplit(settings.PHAEMA_BASE_URL)
    allowed = {f"{base.scheme}://{base.netloc}"} | {o.rstrip("/") for o in settings.PHAEMA_AI_ALLOWED_ORIGINS}
    return origin.rstrip("/") in allowed


def _refuse(status, message):
    response = JsonResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32001, "message": message}},
                            status=status)
    if status == 401:
        response["WWW-Authenticate"] = REALM
    return response


def _sign_in(request):
    from apps.core.api_auth import ApiTokenAuthentication
    from apps.core.models import ApiToken
    from apps.core.outside import is_external

    parts = request.META.get("HTTP_AUTHORIZATION", "").split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None, None, _refuse(401, "Send an API token: Authorization: Bearer <token>.")
    try:
        user, token = ApiTokenAuthentication().authenticate_key(parts[1], request)
    except exceptions.AuthenticationFailed as problem:
        return None, None, _refuse(401, str(problem.detail))
    if not token.allows(ApiToken.ASSISTANT):
        return None, None, _refuse(403, "This API token is not for the AI assistant.")
    if is_external(user):
        return None, None, _refuse(403, "The AI assistant is for council staff only.")
    return user, token, None


@csrf_exempt
def endpoint(request):
    if not settings.PHAEMA_AI_ASSISTANT:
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
    user, token, refusal = _sign_in(request)
    if refusal:
        return refusal
    try:
        message = json.loads(request.body or b"")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse(mcp.error(None, mcp.PARSE_ERROR, "The request is not valid JSON."), status=400)
    if isinstance(message, list):
        return JsonResponse(mcp.error(None, mcp.INVALID_REQUEST, "Send one request at a time."), status=400)
    answer = mcp.handle(message, user, token)
    if answer is None:
        return HttpResponse(status=202)
    return JsonResponse(answer, json_dumps_params={"ensure_ascii": False})
