# SPDX-License-Identifier: AGPL-3.0-or-later
"""The portfolio pages. Everyone with a role can open them, as they can the properties and cases they are drawn from;
rent, arrears and the optional modules follow each person's own access."""
from types import SimpleNamespace

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render

from apps.core.levels import is_report

from . import portfolio_report, portfolios
from .models import Portfolio

WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@login_required
def portfolio_list(request):
    tree = portfolios._tree()
    rows = [{"portfolio": p, "count": len(portfolios.property_ids([p], tree)), "mine": portfolios.leads(request.user, p),
             "departments": [d for d in p.departments.all() if d.active]}
            for p in Portfolio.objects.filter(active=True).select_related("manager", "deputy").prefetch_related("departments")]
    return render(request, "properties/portfolio_list.html", {"rows": rows})


@login_required
def portfolio(request, pk):
    found = get_object_or_404(Portfolio.objects.select_related("manager", "deputy"), pk=pk)
    picture = portfolios.gather(found, request.user)
    wanted = request.GET.get("format")
    if wanted in ("docx", "xlsx"):
        if wanted == "docx":
            from apps.documents import merge
            from apps.documents import render as word

            data = word.to_docx(SimpleNamespace(letterhead=True, prescribed_form=""),
                                portfolio_report.build(picture, request.user), merge.context(user=request.user))
        else:
            data = portfolio_report.to_xlsx(picture)
        response = HttpResponse(data, content_type=WORD if wanted == "docx" else EXCEL)
        name = "".join(c for c in found.name if c.isalnum() or c in " -_")
        response["Content-Disposition"] = f'attachment; filename="Portfolio {name} {picture.today:%Y-%m-%d}.{wanted}"'
        return is_report(response)
    return render(request, "properties/portfolio.html", {
        "portfolio": found, "p": picture, "mine": portfolios.leads(request.user, found), "today": picture.today,
        "facts": portfolio_report.facts(picture)})
