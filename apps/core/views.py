# SPDX-License-Identifier: AGPL-3.0-or-later
import mimetypes
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, SuspiciousFileOperation
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Count, Sum
from django.http import FileResponse, Http404, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils.cache import patch_vary_headers
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _

from apps.leases import events as lease_events
from apps.leases.models import LeaseEvent
from apps.properties.models import Property

from .models import AuditEntry, ModuleSettings

TEXT_SIZES = {"smaller": _("Smaller"), "standard": _("Standard"), "large": _("Large"), "largest": _("Largest")}
THEMES = {"standard": _("Standard"), "dark": _("Dark"), "contrast": _("High contrast"), "auto": _("Match my device")}
SKINS = {"classic": _("Classic"), "clear": _("Clear"), "compact": _("Compact")}
DASHBOARDS = ("mine", "estate")


@login_required
def dashboard(request):
    from .roles import CONTRIBUTORS, SURVEYORS, role_of

    view = request.GET.get("view", "")
    if view not in DASHBOARDS:
        view = request.COOKIES.get("phaema_dashboard", "")
        if view not in DASHBOARDS:
            view = "mine" if role_of(request.user) in (SURVEYORS, CONTRIBUTORS) else "estate"
    response = _my_work(request) if view == "mine" else _estate(request)
    if request.GET.get("view") in DASHBOARDS:
        response.set_cookie("phaema_dashboard", view, max_age=365 * 24 * 3600, samesite="Lax")
    return response


def _my_work(request):
    from . import mywork
    from .roles import SURVEYORS, role_of

    people = mywork.viewable(request.user)
    person = request.user
    wanted = request.GET.get("person", "")
    if wanted.isdigit():
        person = next((p for p in people if p.pk == int(wanted)), None)
        if person is None:
            raise PermissionDenied
    context = mywork.build(person, viewer=request.user)
    from apps.properties import portfolios

    from .team_work import may_give, team

    context.update({"portfolios": portfolios.waiting(person),
                    "can_give_work": may_give(request.user) and (
                        person == request.user or team(request.user).filter(pk=person.pk).exists()),
                    "view": "mine", "people": people if len(people) > 1 else [], "person": person,
                    "is_me": person == request.user,
                    # Tell a surveyor who has no properties yet why the page is empty; others are not expected to.
                    "manages_expected": role_of(person) == SURVEYORS and "finance" not in context})
    return render(request, "core/my_work.html", context)


def _visible_changes(user):
    from .access import audit_visible

    return audit_visible(user, AuditEntry.objects.select_related("user", "content_type"))


def _estate(request):
    P = Property
    by_type = P.objects.values("property_type").annotate(n=Count("id")).order_by("property_type")
    labels = dict(P.PropertyType.choices)

    # Lettable space = the lowest-level records (no parts of their own), so nothing is counted twice.
    leaves = (P.objects.filter(children__isnull=True).exclude(property_type=P.PropertyType.LAND)
              .exclude(occupation=P.Occupation.NOT_APPLICABLE))
    vacant_leaves = leaves.filter(occupation=P.Occupation.VACANT)
    totals = leaves.aggregate(nia=Sum("nia_sqm"))
    vacant = vacant_leaves.aggregate(nia=Sum("nia_sqm"), gia=Sum("gia_sqm"), n=Count("id"))
    vacancy_rate = None
    if totals["nia"] and vacant["nia"] is not None:
        vacancy_rate = (vacant["nia"] / totals["nia"] * 100).quantize(Decimal("0.1"))

    units = P.objects.filter(property_type=P.PropertyType.UNIT)
    context = {
        "property_count": P.objects.count(),
        "unit_count": units.count(),
        "vacant_unit_count": units.filter(occupation=P.Occupation.VACANT).count(),
        "vacant_count": P.objects.filter(occupation=P.Occupation.VACANT).count(),
        "vacant_buildings": P.objects.filter(property_type=P.PropertyType.BUILDING, occupation=P.Occupation.VACANT).count(),
        "vacant_space": vacant,
        "lettable_nia": totals["nia"],
        "vacancy_rate": vacancy_rate,
        "my_count": P.objects.filter(managing_surveyor=request.user).count(),
        "by_type": [(r["property_type"], labels.get(r["property_type"], r["property_type"]), r["n"]) for r in by_type],
        "lease_events": lease_events.event_summary(),
        "tenancies_at_will": lease_events.tenancies_at_will(),
        "essence": lease_events.essence_summary(),
        "documents_review": lease_events.documents_for_review(),
        "my_events": LeaseEvent.objects.filter(assigned_to=request.user, status__in=("open", "in_progress")).count(),
        "my_overdue": LeaseEvent.objects.filter(assigned_to=request.user, status__in=("open", "in_progress"),
                                                due_date__lt=date.today()).count(),
        "rent_roll": lease_events.rent_roll(),
        "recent_changes": _with_targets(_visible_changes(request.user)[:10]),
    }
    from apps.cases.views import cases_summary

    context["cases"] = cases_summary(request.user)
    from . import access

    settings = ModuleSettings.load()
    if access.can_use(request.user, "maintenance", settings):
        from apps.maintenance.workflow import summary

        context["maintenance"] = summary(request.user)
    if access.can_use(request.user, "valuations", settings):
        from apps.valuations.models import AuditReview, Valuation

        context["valuations"] = {
            "mine": Valuation.objects.filter(valuer__user=request.user).exclude(status="accepted").count(),
            "audits": AuditReview.objects.filter(assigned_to=request.user, status="open").count()}
        from apps.core.roles import is_administrator

        if is_administrator(request.user) or request.user.managed_properties.exists():
            from apps.valuations.reinstatement import due as reinstatement_due

            context["valuations"]["reinstatement_due"] = len(reinstatement_due())
    if access.can_use(request.user, "compliance", settings):
        from apps.compliance.workflow import summary as compliance_summary

        context["compliance"] = compliance_summary()
        from apps.compliance.energy import below_minimum

        context["compliance"]["below_minimum"] = len(below_minimum())
    if access.can_use(request.user, "energy", settings):
        from apps.energy import carbon

        context["energy"] = {"gaps": len(carbon.gaps()), "no_meters": len(carbon.buildings_without_meters())}
    service = access.scope(request.user, "servicecharges", settings)
    if service:
        from apps.servicecharges.deadlines import upcoming

        context["service_deadlines"] = upcoming(user=request.user)
    ledger = access.scope(request.user, "ledger", settings)
    if ledger:
        from apps.ledger import billing

        leases = access.patch_leases(request.user) if ledger == "patch" else None
        summary = billing.arrears_summary(leases=leases)
        context["ledger"] = {"arrears": summary["total"], "arrears_count": summary["count"],
                             "collection": billing.collection(leases=leases), "patch": ledger == "patch"}
    context["view"] = "estate"
    return render(request, "core/dashboard.html", context)


def _target(entry):
    """The page for the record an audit entry is about, if it still exists."""
    model = entry.content_type.model_class()
    if model is None or not hasattr(model, "get_absolute_url"):
        return None
    try:
        return model.objects.get(pk=entry.object_id).get_absolute_url()
    except (model.DoesNotExist, ValueError):
        return None


def _with_targets(entries):
    entries = list(entries)
    for e in entries:
        e.target_url = _target(e)
    return entries


@login_required
def change_list(request):
    from .access import audit_visible

    qs = audit_visible(request.user, AuditEntry.objects.select_related("user", "content_type"))
    user_id = request.GET.get("user", "")
    if user_id == "system":
        qs = qs.filter(user__isnull=True)
    elif user_id.isdigit():
        qs = qs.filter(user_id=int(user_id))
    from apps.reports import datasets, export

    exported = export.download(request, "Change log", datasets.get("changes"), qs)
    if exported:
        return exported
    page = Paginator(qs, 50).get_page(request.GET.get("page"))
    page.object_list = _with_targets(page.object_list)
    users = get_user_model().objects.filter(auditentry__isnull=False).distinct().order_by("first_name", "username")
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "core/change_list.html", {"page_obj": page, "users": users, "selected_user": user_id,
                                                     "querystring": params.urlencode()})


@login_required
def change_detail(request, pk):
    from .access import audit_visible

    entry = get_object_or_404(audit_visible(request.user, AuditEntry.objects.select_related("user", "content_type")),
                              pk=pk)
    model = entry.content_type.model_class()
    rows = []
    for name, values in (entry.changes or {}).items():
        before, after = (values + [None, None])[:2] if isinstance(values, list) else (None, values)
        label, before_txt, after_txt = name, before, after
        if model is not None:
            try:
                field = model._meta.get_field(name)
                label = str(field.verbose_name)
                before_txt, after_txt = _display(field, before, request.user), _display(field, after, request.user)
            except Exception:  # noqa: S110 - field removed since the change was made: show the raw name
                pass
        rows.append((label, before_txt, after_txt))
    return render(request, "core/change_detail.html", {"entry": entry, "rows": rows, "target_url": _target(entry)})


def _display(field, value, user):
    if value in (None, ""):
        return ""
    if field.choices:
        return dict((str(k), v) for k, v in field.flatchoices).get(str(value), value)
    if field.is_relation and field.related_model is not None:
        try:
            related = field.related_model.objects.get(pk=value)
            if field.related_model._meta.label == "projects.Project":
                from apps.projects.rules import can_see

                if not can_see(user, related):
                    return _("A confidential project")
            return str(related)
        except Exception:
            return f"{value} (no longer exists)"
    if field.get_internal_type() == "BooleanField":
        return "Yes" if value == "True" else "No"
    if field.get_internal_type() == "MultiPolygonField":
        return "Boundary drawn"
    return value


@login_required
def protected_file(request, path):
    """Serve an uploaded photo or document to someone who may open the record it belongs to (see core/file_access.py).
    Anyone else gets "not found", as for a file that does not exist, so the address reveals nothing. Project papers
    are served by the project pages, which check that the person can see the project."""
    from . import file_access

    if path.startswith("projects/") or not file_access.may_open(request.user, path):
        raise Http404
    try:
        if not default_storage.exists(path):
            raise Http404
        handle = default_storage.open(path, "rb")
    except SuspiciousFileOperation:
        raise Http404
    content_type = mimetypes.guess_type(path)[0] or "application/octet-stream"
    from . import viewer

    filename = path.rsplit("/", 1)[-1]
    if viewer.wants_viewer(request, content_type):
        handle.close()
        return viewer.page(request, viewer.describe(path), stored=path)
    if content_type == "application/pdf" and viewer.wants_download(request):
        filename = viewer.describe(path)["filename"]
    if content_type == "application/pdf":
        from . import ocr

        served = ocr.serving_name(path, searchable=viewer.wants_searchable(request))
        if served != path:
            handle.close()
            handle = default_storage.open(served, "rb")
    inline = content_type in ("application/pdf", "image/jpeg", "image/png") and not viewer.wants_download(request)
    response = FileResponse(handle, content_type=content_type, as_attachment=not inline, filename=filename)
    response["Cache-Control"] = "private, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    if content_type == "application/pdf":
        patch_vary_headers(response, ["Accept"])     # a browser opening this address gets the viewer page instead
    return response


def _remember(request, cookie, value):
    target = request.GET.get("next") or "/"
    if not url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        target = "/"
    response = HttpResponseRedirect(target)
    response.set_cookie(cookie, value, max_age=365 * 24 * 3600, samesite="Lax")
    return response


def set_language(request, code):
    if code not in dict(settings.LANGUAGES):
        raise Http404
    return _remember(request, settings.LANGUAGE_COOKIE_NAME, code)


def set_text_size(request, size):
    if size not in TEXT_SIZES:
        raise Http404
    return _remember(request, "phaema_text_size", size)


def set_skin(request, skin):
    if skin not in SKINS:
        raise Http404
    return _remember(request, "phaema_skin", skin)


def set_theme(request, theme):
    if theme not in THEMES:
        raise Http404
    return _remember(request, "phaema_theme", theme)


def health(request):
    """Used by phaema.sh after an update or a refresh. It asks PostGIS, not only the database: PostGIS can fail to load
    while the database answers, and then most pages fail."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT postgis_version()")
    return JsonResponse({"status": "ok"})


def health_full(request):
    """Each health check's result, for a monitoring service that sends PHAEMA_HEALTH_TOKEN as a bearer token.
    Only the names and results: the messages can name accounts and stay on the server."""
    import hmac

    from django.conf import settings

    from . import health as checks

    token = settings.PHAEMA_HEALTH_TOKEN
    sent = request.META.get("HTTP_AUTHORIZATION", "").removeprefix("Bearer ").strip()
    if not token or not hmac.compare_digest(sent.encode(), token.encode()):
        raise Http404
    results = checks.run()
    overall = "problem" if checks.problems(results) else "ok"
    response = JsonResponse({"status": overall, "checks": {r.name: r.status for r in results}},
                            status=200 if overall == "ok" else 503)
    response["Cache-Control"] = "no-store"
    return response
