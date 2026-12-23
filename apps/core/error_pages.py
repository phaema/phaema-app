# SPDX-License-Identifier: AGPL-3.0-or-later
"""What people see when a page is refused, missing or out of date: what happened, and what to do next.

The page for a fault in PHAEMA itself is templates/500.html. Django shows it without running any of this, so that it
appears even when the fault is in the database or the page layout."""
from django.shortcuts import render

LAYOUTS = (("/tenant/", "portal/base.html"), ("/contractor/", "contractor/base.html"))


def _page(request, template, status, **context):
    layout = next((base for prefix, base in LAYOUTS if request.path.startswith(prefix)), "base.html")
    return render(request, template, {"layout": layout, "staff_page": layout == "base.html", **context},
                  status=status)


def refused(request, exception=None):
    """403. The reason is shown when the code gave one: those are written for the person."""
    return _page(request, "errors/refused.html", 403, reason=str(exception or ""))


def not_found(request, exception=None):
    """404, in the same words whether the record never existed or has been deleted."""
    return _page(request, "errors/not_found.html", 404)


def out_of_date(request, reason=""):
    """The security check on a form failed, nearly always because the page was open since before signing in again."""
    return _page(request, "errors/out_of_date.html", 403)
