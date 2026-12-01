# SPDX-License-Identifier: AGPL-3.0-or-later
"""Microsoft 365 stage 3: keep the council's shared Outlook calendar in step with PHAEMA's key dates.

Run every hour from daily_tasks when the option is ticked. Each key date becomes an all-day, "free" entry with a
link back to PHAEMA. PHAEMA remembers what it wrote (OutlookEntry), so it changes an entry when the date or title
changes and removes it when the date is done, cancelled or more than 30 days past. A run does at most MAX_CHANGES
changes, so the first run on a large estate is spread over a few hours rather than hitting Microsoft's limits.
"""
import hashlib
import logging
from datetime import date, timedelta

from django.conf import settings

from apps.core.keydates import KINDS, key_dates

from . import graph
from .models import OutlookEntry

log = logging.getLogger(__name__)

MAX_CHANGES = 400
TIME_ZONE = "Europe/London"


def _fingerprint(k):
    return hashlib.sha256(f"{k.on}|{k.title}|{k.detail}|{k.path}".encode()).hexdigest()


def _event(k):
    link = settings.PHAEMA_BASE_URL.rstrip("/") + k.path
    text = f"{k.detail}\n\n" if k.detail else ""
    return {
        "subject": k.title,
        "body": {"contentType": "Text", "content": f"{text}Open in PHAEMA: {link}\n\nWritten by PHAEMA. Changes "
                                                   "made here are replaced at the next update."},
        "start": {"dateTime": f"{k.on:%Y-%m-%d}T00:00:00", "timeZone": TIME_ZONE},
        "end": {"dateTime": f"{k.on + timedelta(days=1):%Y-%m-%d}T00:00:00", "timeZone": TIME_ZONE},
        "isAllDay": True,
        "showAs": "free",
        "isReminderOn": False,
    }


def sync(max_changes=MAX_CHANGES, today=None):
    """Bring the shared calendar up to date. Returns counts; raises GraphError if Microsoft 365 refuses."""
    today = today or date.today()
    wanted = {k.key: k for k in key_dates(None, kinds=KINDS, since=today - timedelta(days=30),
                                          until=today + timedelta(days=731))}
    held = {e.key: e for e in OutlookEntry.objects.all()}
    path = graph.calendar_events_path()
    done = {"added": 0, "changed": 0, "removed": 0, "left": 0}

    def budget():
        return done["added"] + done["changed"] + done["removed"] < max_changes

    for key in sorted(set(held) - set(wanted)):
        if not budget():
            done["left"] += 1
            continue
        try:
            graph.call("DELETE", f"{path}/{held[key].graph_id}", doing="remove an entry from the shared calendar")
        except graph.GraphError as err:
            if "(404)" not in str(err):  # already deleted in Outlook: just forget it
                raise
        held[key].delete()
        done["removed"] += 1
    for key, k in wanted.items():
        print_ = _fingerprint(k)
        entry = held.get(key)
        if entry and entry.fingerprint == print_:
            continue
        if not budget():
            done["left"] += 1
            continue
        if entry:
            try:
                graph.call("PATCH", f"{path}/{entry.graph_id}", _event(k), doing="change an entry in the shared calendar")
                entry.fingerprint = print_
                entry.save(update_fields=["fingerprint", "updated_at"])
                done["changed"] += 1
                continue
            except graph.GraphError as err:
                if "(404)" not in str(err):
                    raise
                entry.delete()  # someone deleted it in Outlook: write it again
        made = graph.call("POST", path, _event(k), doing="add an entry to the shared calendar")
        OutlookEntry.objects.update_or_create(key=key, defaults={"graph_id": made["id"], "fingerprint": print_})
        done["added"] += 1
    log.info("Shared Outlook calendar: %s", done)
    return done
