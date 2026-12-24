# SPDX-License-Identifier: AGPL-3.0-or-later
"""Surveyor levels, and who may take records out of PHAEMA.

A surveyor is at one of three levels. The council names them and decides what each can do, under Administration,
Surveyor levels. Levels narrow what the Surveyor role allows; they never add to it, and never change which records a
person sees.

Downloads are stopped in one place, DownloadsMiddleware, which looks at what is about to be sent. Any spreadsheet or
CSV file PHAEMA makes is caught, so a new page with a download needs no check of its own. Files people stored (a
document on a case, say) are not reports and stay open. Mark a Word report with is_report()."""
from django.http import FileResponse
from django.shortcuts import render

from .roles import ADMINISTRATORS, SURVEYORS, role_of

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
