# SPDX-License-Identifier: AGPL-3.0-or-later
"""Limits on guessing passwords and two-step codes, and the address a request really came from.

Wrong passwords are counted for the account tried and for the connection they came from, over a rolling window.
Past the limit, sign-in is refused, even with the right password, until the window has passed. This covers the
sign-in page, the administration site and the API (which signs in with a password on every request), because
all of them check passwords through the same sign-in backend.

Wrong two-step codes are counted separately for each account, across every sign-in, so knowing the password does not
give a fresh set of guesses at the code.

The counts are kept in the shared cache (a table in the database), so every web worker sees the same numbers.
"""
import hashlib
import logging
import time

from django.conf import settings
from django.core.cache import cache

# Failed and refused sign-ins go to this logger, so a council can send them to its security monitoring. A pause is
# also kept as a SecurityEvent, which the hourly health check reports to administrators.
security_log = logging.getLogger("phaema.security")


def client_ip(request):
    """The address of the person making the request.

    The X-Forwarded-For header is only believed when PHAEMA runs behind the council's HTTPS proxy
    (BEHIND_HTTPS_PROXY), and then only the address the proxy itself added (the last one). Anything earlier in
    the header was sent by the browser and could be made up.
    """
    meta = getattr(request, "META", {}) or {}
    if getattr(settings, "PHAEMA_BEHIND_HTTPS_PROXY", False):
        forwarded = [part.strip() for part in meta.get("HTTP_X_FORWARDED_FOR", "").split(",") if part.strip()]
        if forwarded:
            return forwarded[-1]
    return meta.get("REMOTE_ADDR", "") or "unknown"


def _key(kind, value):
    return f"signin-fail:{kind}:" + hashlib.sha256(str(value).strip().lower().encode()).hexdigest()


def _recent(key):
    cutoff = time.time() - settings.PHAEMA_SIGNIN_WINDOW_SECONDS
    return [t for t in (cache.get(key) or []) if t > cutoff]


def _limits(username, request):
    out = []
    if username:
        out.append(("account", _key("account", username), settings.PHAEMA_SIGNIN_MAX_PER_ACCOUNT))
    if request is not None:
        out.append(("address", _key("ip", client_ip(request)), settings.PHAEMA_SIGNIN_MAX_PER_ADDRESS))
    return out


def blocked(username, request):
    """Whether sign-in for this account, or from this connection, is paused after too many wrong passwords."""
    if any(len(_recent(key)) >= limit for _kind, key, limit in _limits(username, request)):
        security_log.warning("Sign-in refused while paused: account %r from %s", _clip(username),
                             client_ip(request) if request is not None else "unknown")
        return True
    return False


def record_failure(username, request):
    now = time.time()
    address = client_ip(request) if request is not None else ""
    security_log.info("Wrong password: account %r from %s", _clip(username), address or "unknown")
    paused = []
    for kind, key, limit in _limits(username, request):
        times = [*_recent(key), now][-200:]
        cache.set(key, times, settings.PHAEMA_SIGNIN_WINDOW_SECONDS)
        if len(times) == limit:  # this failure reached the limit, so sign-in is paused from now
            paused.append(kind)
    if paused:
        _record_pause(username, address, paused)


def _clip(username):
    return str(username or "")[:150]


# Two-step codes. Call these holding the lock on the person's device (two_step.check does), so that guesses sent at
# the same moment are all counted.

def codes_blocked(user):
    return len(_recent(_key("code", user.pk))) >= settings.PHAEMA_SIGNIN_MAX_PER_ACCOUNT


def record_wrong_code(user, request):
    """Count a wrong code. Returns whether this one reached the limit, so codes are now paused."""
    key = _key("code", user.pk)
    times = [*_recent(key), time.time()][-200:]
    cache.set(key, times, settings.PHAEMA_SIGNIN_WINDOW_SECONDS)
    security_log.info("Wrong two-step code: account %r from %s", _clip(user.get_username()), client_ip(request))
    return len(times) == settings.PHAEMA_SIGNIN_MAX_PER_ACCOUNT


def clear_codes(user):
    cache.delete(_key("code", user.pk))


def record_code_pause(user, request):
    _record_pause(user.get_username(), client_ip(request), ["account"], "wrong two-step codes")


def _record_pause(username, address, kinds, why="wrong passwords"):
    from .models import SecurityEvent

    what = " and ".join("this account" if k == "account" else "this address" for k in kinds)
    security_log.warning("Sign-in paused for %s minutes for %s: account %r from %s", minutes(), what,
                         _clip(username), address or "unknown")
    try:
        SecurityEvent.objects.create(kind=SecurityEvent.Kind.PAUSED, username=_clip(username),
                                     address=(address or "")[:64], detail=f"Paused for {what}: {why}")
    except Exception:  # never let the record stop the sign-in page answering
        security_log.exception("Could not record the sign-in pause")


def clear(username):
    """A successful sign-in clears the account's count (not the connection's)."""
    if username:
        cache.delete(_key("account", username))


def minutes():
    return max(1, settings.PHAEMA_SIGNIN_WINDOW_SECONDS // 60)
