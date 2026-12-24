# SPDX-License-Identifier: AGPL-3.0-or-later
"""Surveyor levels, and who may take records out of PHAEMA.

A surveyor is at one of three levels. The council names them and decides what each can do, under Administration,
Surveyor levels. Levels narrow what the Surveyor role allows, and never change which records a person
sees. One adds to it: giving out the work of the people they supervise (team_work.py).

Downloads are stopped in one place, DownloadsMiddleware, which looks at what is about to be sent. Any spreadsheet or
CSV file PHAEMA makes is caught, so a new page with a download needs no check of its own. Files people stored (a
document on a case, say) are not reports and stay open. Mark a Word report with is_report()."""
from django.http import FileResponse
from django.shortcuts import render

from .roles import ADMINISTRATORS, SURVEYORS, can_edit, role_of

SPREADSHEETS = ("text/csv", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
# Published data, the portals (which have their own people) and the blank templates and checks used to import records.
OPEN_PREFIXES = ("/open-data/", "/tenant/", "/contractor/", "/import/")
OPEN_VIEWS = ("properties:import-template",)


def level_of(user):
    """The surveyor's level, or None for anyone who is not a surveyor."""
    from .models import StaffProfile, SurveyorLevel

    if role_of(user) != SURVEYORS:
        return None
    if not hasattr(user, "_phaema_level"):
        code = StaffProfile.objects.filter(user=user).values_list("level", flat=True).first() or SurveyorLevel.Code.STANDARD
        user._phaema_level = SurveyorLevel.objects.filter(code=code).first() or SurveyorLevel(code=code, name=code)
    return user._phaema_level


def can_download(user):
    """Download reports and lists (Excel, CSV, and Word for whole-estate reports)."""
    from .models import ModuleSettings

    role = role_of(user)
    if role in (None, ADMINISTRATORS):
        return role == ADMINISTRATORS
    return level_of(user).can_download if role == SURVEYORS else ModuleSettings.load().viewers_can_download


def can_share_reports(user):
    """Share a report they made with everyone. Contributors and viewers can, as before levels arrived."""
    level = level_of(user)
    return level.can_share_reports if level else role_of(user) is not None


def may(user, right):
    """One of the rights on SurveyorLevel that narrow the Surveyor role, such as "can_record_outcomes". Administrators
    have them all; contributors and viewers none. It says nothing about which records: check that as well."""
    level = level_of(user)
    return getattr(level, right) if level else role_of(user) == ADMINISTRATORS


def can_change_agreement(user, lease):
    """Change an agreement's terms. can_edit() alone is enough for its notes, documents and dates added by hand."""
    return may(user, "can_change_agreements") and can_edit(user, lease)


def can_record_outcome(user, event):
    """Record what happened at a review, break, option or expiry. Where the managing surveyor's level does not include
    it, the people who supervise them can do it for them, so the work does not have to wait for an administrator."""
    if not event.changes_agreement:
        return can_edit(user, event)
    if not may(user, "can_record_outcomes"):
        return False
    if can_edit(user, event):
        return True
    from django.contrib.auth import get_user_model

    from .access import chain

    below = get_user_model().objects.filter(pk__in=chain(user), managed_properties__leases=event.lease_id).distinct()
    return any(role_of(u) == SURVEYORS and not may(u, "can_record_outcomes") for u in below)


def order_limit(user=None):
    """What this person may order without approval. With nobody to ask about (a contractor's own entry, say), the
    council's limit."""
    from .models import ModuleSettings

    level = level_of(user) if user is not None else None
    if level is not None and level.order_limit is not None:
        return level.order_limit
    return ModuleSettings.load().order_approval_limit


def can_approve_order(user, amount):
    """Whether this person may approve someone else's works order of this amount. Administrators may approve any; a
    surveyor, up to the figure on their level, or else what they may order without approval themselves."""
    role = role_of(user)
    if role != SURVEYORS:
        return role == ADMINISTRATORS
    limit = level_of(user).approval_limit
    return amount <= (order_limit(user) if limit is None else limit)


def is_report(response):
    """Mark a Word document that reports on the whole estate, so it is treated as a download of records."""
    response.phaema_report = True
    return response


def _takes_records_out(request, response):
    if isinstance(response, FileResponse) or request.path.startswith(OPEN_PREFIXES):
        return False
    match = request.resolver_match
    if match and match.view_name in OPEN_VIEWS:
        return False
    return getattr(response, "phaema_report", False) or response.get("Content-Type", "").startswith(SPREADSHEETS)


class DownloadsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        user = getattr(request, "user", None)
        if (user is not None and user.is_authenticated and role_of(user) is not None
                and _takes_records_out(request, response) and not can_download(user)):
            return render(request, "core/no_download.html", {"level": level_of(user)}, status=403)
        return response
