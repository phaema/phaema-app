# SPDX-License-Identifier: AGPL-3.0-or-later
"""PHAEMA's MCP server: the Model Context Protocol over Streamable HTTP, without sessions or streaming.

Each POST to /mcp carries one JSON-RPC message and gets one JSON reply (notifications get 202 and no body). Only
the parts PHAEMA needs are here: initialize, ping, tools/list and tools/call. There are no resources or prompts,
and the server never calls back to the AI. Written in full here, rather than with a framework, so that it is short
enough for a council's security team to read.
"""
import json
import time

from django.conf import settings
from django.core.cache import cache

from . import privacy, tools
from .models import ToolCall

PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS = -32700, -32600, -32601, -32602
ARGUMENT_TEXT_LIMIT = 200


class RpcError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def reply(message_id, result):
    return {"jsonrpc": "2.0", "id": message_id, "result": result}


def error(message_id, code, message):
    return {"jsonrpc": "2.0", "id": message_id, "error": {"code": code, "message": message}}


def handle(message, caller):
    """One JSON-RPC message in, the reply out (None for a notification). caller is views.Caller: the person, and
    how they signed in."""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return error(message.get("id") if isinstance(message, dict) else None, INVALID_REQUEST,
                     "Send one JSON-RPC 2.0 request.")
    if "id" not in message:
        return None  # a notification, such as notifications/initialized: nothing to say
    message_id, method = message["id"], message["method"]
    params = message.get("params") or {}
    if not isinstance(params, dict):
        return error(message_id, INVALID_PARAMS, "params must be an object.")
    try:
        if method == "initialize":
            return reply(message_id, _initialize(params))
        if method == "ping":
            return reply(message_id, {})
        if method == "tools/list":
            return reply(message_id, {"tools": [tool.schema() for tool in tools.TOOLS]})
        if method == "tools/call":
            return reply(message_id, call_tool(params, caller))
        raise RpcError(METHOD_NOT_FOUND, f"PHAEMA does not offer {method}.")
    except RpcError as problem:
        return error(message_id, problem.code, problem.message)


def _initialize(params):
    asked = params.get("protocolVersion")
    version = asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
    return {"protocolVersion": version, "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "phaema", "title": "PHAEMA", "version": settings.PHAEMA_VERSION},
            "instructions": tools.INSTRUCTIONS}


def _over_limit(user):
    """Whether this person has used up their tool calls for this hour (PHAEMA_AI_CALLS_PER_HOUR)."""
    most = int(getattr(settings, "PHAEMA_AI_CALLS_PER_HOUR", 60))
    key = f"ai-calls:{user.pk}:{int(time.time() // 3600)}"
    if cache.add(key, 1, timeout=3700):
        return most < 1
    try:
        count = cache.incr(key)
    except ValueError:  # the count expired between add and incr
        cache.set(key, 1, timeout=3700)
        count = 1
    return count > most


def _logged_arguments(arguments):
    """What the log keeps of the arguments: short values only, so it never becomes a second copy of anything."""
    kept = {}
    for name, value in list(arguments.items())[:10]:
        if isinstance(value, str):
            value = value[:ARGUMENT_TEXT_LIMIT]
        elif not isinstance(value, (int, float, bool)) and value is not None:
            value = str(value)[:ARGUMENT_TEXT_LIMIT]
        kept[str(name)[:40]] = value
    return kept


def _result(payload, is_error=False):
    if is_error:
        return {"content": [{"type": "text", "text": payload}], "isError": True}
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, default=str)}],
            "structuredContent": payload, "isError": False}


def call_tool(params, caller):
    user = caller.user
    name = params.get("name")
    arguments = params.get("arguments") or {}
    tool = tools.BY_NAME.get(name) if isinstance(name, str) else None
    if tool is None:
        raise RpcError(INVALID_PARAMS, f"PHAEMA has no tool called {name}.")
    if not isinstance(arguments, dict):
        raise RpcError(INVALID_PARAMS, "arguments must be an object.")
    unknown = set(arguments) - set(tool.properties)
    started = time.monotonic()
    log = ToolCall(user=user, via=caller.via, token=caller.token, connection=caller.connection, tool=name,
                   arguments=_logged_arguments(arguments), personal_data=privacy.mode())

    def finish(outcome, rows=0, truncated=False):
        log.outcome, log.rows, log.truncated = outcome, rows, truncated
        log.duration_ms = int((time.monotonic() - started) * 1000)
        log.save()

    if _over_limit(user):
        finish(ToolCall.Outcome.LIMITED)
        return _result("Too many requests this hour. Try again later, or use PHAEMA's own pages.", is_error=True)
    if unknown:
        finish(ToolCall.Outcome.ERROR)
        return _result(f"{name} does not take: {', '.join(sorted(map(str, unknown)))}.", is_error=True)
    missing = [arg for arg in tool.required if not arguments.get(arg)]
    if missing:
        finish(ToolCall.Outcome.ERROR)
        return _result(f"{name} needs: {', '.join(missing)}.", is_error=True)
    try:
        payload, rows, truncated = tool.handler(user, arguments)
    except tools.ToolProblem as problem:
        finish(problem.outcome)
        return _result(str(problem), is_error=True)
    payload = {**payload, "personal_data": privacy.mode()}
    finish(ToolCall.Outcome.OK, rows, truncated)
    return _result(payload)
