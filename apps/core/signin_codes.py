# SPDX-License-Identifier: AGPL-3.0-or-later
"""One-time sign-in codes for the tenant and contractor portals: how many may be asked for, and which one a browser may
use. A code works only in the browser that asked for it, so someone who knows a tenant's address and asks for codes
cannot use up the tenant's tries, cancel the tenant's code or, from one connection, use up the tenant's requests."""
from django.core.cache import cache

from .throttle import client_ip

PER_CONNECTION = 5  # codes an hour to one address, asked for from one connection
PER_ADDRESS = 10  # codes an hour to one address, however many connections ask
KEEP = 5  # codes one browser may have waiting


def limited(key, limit):
    """Count one use of `key` and say whether it is past `limit` in the hour."""
    count = cache.get(key, 0)
    if count >= limit:
        return True
    cache.set(key, count + 1, 3600)
    return False


def may_send(portal, email, request):
    return not (limited(f"{portal}-codes:{email}:{client_ip(request)}", PER_CONNECTION)
                or limited(f"{portal}-codes:{email}", PER_ADDRESS))


def remember(session, key, row):
    session[key] = [*session.get(key, []), row.pk][-KEEP:]


def match(rows, session, key, code):
    """The code sent to this browser that was typed in, or None. Newest first; a wrong try counts against each."""
    for row in rows.filter(pk__in=session.get(key, []), used_at__isnull=True).order_by("-created_at"):
        if row.matches(code):
            return row
    return None
