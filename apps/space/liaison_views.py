# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pages for occupier contacts (/occupier/): their department's buildings, and recording headcount."""
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _

from apps.properties import portfolios

from . import department, liaison, summary
from .models import Headcount, OccupancyCount, UseFigure, UseMeasure, YearlyConfirmation


def _contact_only(view):
    """Signed in and named on an occupier, with the space module on; anyone else gets 404."""

    @login_required
    def wrapped(request, *args, **kwargs):
        if not liaison.is_contact(request.user):
            raise Http404
        return view(request, *args, **kwargs)

    wrapped.__name__ = view.__name__
    return wrapped


@_contact_only
def home(request):
    mine = liaison.occupiers_for(request.user)
    editable = liaison.editable_for(request.user)
    rows = []
    for building in liaison.buildings_for(request.user):
        held = [h for h in summary.holdings(building) if h.occupier.pk in {o.pk for o in mine}]
        rows.append({"building": building, "holdings": held,
                     "people": sum(h.people or 0 for h in held),
                     "capacity": sum(h.capacity for h in held)})
    due = {b.pk for _o, b in department.due_for(request.user)}
    for row in rows:
        row["confirm_due"] = row["building"].pk in due
    return render(request, "space/liaison_home.html", {
        "portfolios": portfolios.for_occupiers(liaison.named_on(request.user)),
        "named": liaison.named_on(request.user), "rows": rows, "can_record": bool(editable),
        "year_label": department.financial_year_label(department.current_year())})


@_contact_only
def building(request, pk):
    prop = get_object_or_404(liaison.buildings_for(request.user), pk=pk)
    mine = {o.pk for o in liaison.occupiers_for(request.user)}
    editable = liaison.editable_for(request.user)
    held = summary.holdings(prop)
    own = [h for h in held if h.occupier.pk in mine]
    recordable = [h.occupier for h in own if h.occupier.pk in editable]
    if request.method == "POST":
        return _record_headcount(request, prop, recordable)
    from apps.maintenance.reports import enabled as repairs_on

    ctx = {
        "object": prop, "rows": summary.stacking(prop), "holdings": own, "recordable": recordable,
        "surveyor": prop.managing_surveyor, "portfolios": portfolios.for_occupiers(h.occupier for h in own), "today": date.today(),
        "history": Headcount.objects.filter(building=prop, occupier_id__in=mine).select_related("occupier")[:10],
    }
    from apps.cases import requests as asks

    ctx["can_ask"] = bool(recordable) and asks.department_types().exists()
    ctx["requests"] = list(asks.department_cases(request.user).filter(property__in=_building_parts(prop))[:20])
    ctx["request_url"] = "occupier:request"
    if repairs_on():
        from apps.maintenance.models import RepairReport

        ctx["can_report"] = bool(recordable)
        ctx["repairs"] = list(RepairReport.objects.filter(occupier_id__in=mine, property__in=_building_parts(prop))
                              .select_related("job").order_by("-created_at")[:20])
    # Later stages: building safety (read only), yearly confirmation, occupancy counts, public use, costs.
    ctx["safety"] = department.safety(prop)
    ctx["confirm_due"] = [o for o, b in department.due_for(request.user) if b.pk == prop.pk]
    ctx["confirmations"] = list(YearlyConfirmation.objects.filter(building=prop, occupier_id__in=mine)
                                .select_related("occupier")[:6])
    ctx["year_label"] = department.financial_year_label(department.current_year())
    ctx["count_summaries"] = department.count_summaries(prop, mine)
    ctx["use_figures"] = list(UseFigure.objects.filter(building=prop).select_related("measure")[:10])
    year = department.cost_year(prop)
    ctx["dept_costs"] = department.costs_for(request.user, prop, year)
    from apps.energy import department as energy

    if energy.shows_energy():
        ctx["energy_years"] = energy.building_years(prop)
    ctx["can_read_meters"] = bool(recordable) and energy.takes_readings() and bool(energy.meters(prop))
    return render(request, "space/liaison_building.html", ctx)


def _building_parts(prop):
    from apps.properties.models import Property

    return Property.objects.filter(pk__in=[prop.pk, *prop._descendant_ids()]).order_by("reference")


@_contact_only
def repair(request, pk):
    """A property liaison reports a repair at one of their department's buildings, into the triage queue."""
    from apps.maintenance import reports

    if not reports.enabled():
        raise Http404
    prop = get_object_or_404(liaison.buildings_for(request.user), pk=pk)
    mine = {o.pk for o in liaison.occupiers_for(request.user)}
    editable = liaison.editable_for(request.user)
    recordable = [h.occupier for h in summary.holdings(prop) if h.occupier.pk in mine and h.occupier.pk in editable]
    if not recordable:
        raise Http404
    form = reports.RepairForm(request.POST or None, request.FILES or None, properties=_building_parts(prop))
    if request.method == "POST" and form.is_valid():
        occupier = next((o for o in recordable if str(o.pk) == request.POST.get("occupier")), recordable[0])
        report = reports.submit(form, source="department", occupier=occupier, user=request.user,
                                reporter_name=request.user.get_full_name() or request.user.username)
        messages.success(request, _("Repair reported. Your reference is %(ref)s.") % {"ref": report.reference})
        return redirect("occupier:building", pk=prop.pk)
    return render(request, "space/liaison_repair.html", {"object": prop, "form": form, "occupiers": recordable})


def _record_headcount(request, prop, recordable):
    occupier = next((o for o in recordable if str(o.pk) == request.POST.get("occupier")), None)
    if occupier is None:
        raise Http404
    errors = []
    try:
        people = int(request.POST.get("people", ""))
        if people < 0:
            raise ValueError
    except ValueError:
        errors.append(_("Enter the number of people based here, as a whole number."))
        people = None
    fte = request.POST.get("fte", "").strip()
    try:
        fte = round(float(fte), 1) if fte else None
        if fte is not None and fte < 0:
            raise ValueError
    except ValueError:
        errors.append(_("Enter the full-time equivalent as a number, such as 42.5, or leave it blank."))
    try:
        counted_on = date.fromisoformat(request.POST.get("counted_on") or date.today().isoformat())
        if counted_on > date.today():
            errors.append(_("The date cannot be in the future."))
    except ValueError:
        errors.append(_("Enter the date as day, month and year."))
        counted_on = date.today()
    if errors:
        for error in errors:
            messages.error(request, error)
        return redirect("occupier:building", pk=prop.pk)
    name = request.user.get_full_name() or request.user.get_username()
    Headcount.objects.update_or_create(
        building=prop, occupier=occupier, counted_on=counted_on,
        defaults={"people": people, "fte": fte, "source": _("Entered by %(name)s for %(occupier)s")
                  % {"name": name, "occupier": occupier.name},
                  "from_department": True, "checked_by": None, "checked_on": None})
    messages.success(request, _("Headcount recorded. %(surveyor)s will check it.") % {
        "surveyor": (prop.managing_surveyor.get_full_name() if prop.managing_surveyor else "") or _("The estates team")})
    return redirect("occupier:building", pk=prop.pk)


def to_check(user):
    """Headcounts entered by departments, not yet checked, for buildings this surveyor manages."""
    return (Headcount.objects.filter(from_department=True, checked_on__isnull=True, building__managing_surveyor=user)
            .select_related("building", "occupier"))


@login_required
def check(request, pk):
    """The managing surveyor (or an administrator) looks at a department's headcount and marks it checked.
    Works without the space module's access area, since the surveyor of the building is the one who checks."""
    from apps.core.access import can_use
    from apps.core.roles import is_administrator

    item = get_object_or_404(Headcount.objects.select_related("building", "occupier", "created_by"), pk=pk,
                             from_department=True)
    if not (is_administrator(request.user) or item.building.managing_surveyor_id == request.user.pk):
        raise Http404
    if request.method == "POST":
        item.checked_by, item.checked_on = request.user, date.today()
        item.save(update_fields=["checked_by", "checked_on", "updated_at"])
        messages.success(request, _("Headcount marked as checked."))
        if can_use(request.user, "space"):
            return redirect("space:building", pk=item.building_id)
        return redirect(item.building.get_absolute_url())
    earlier = (Headcount.objects.filter(building=item.building, occupier=item.occupier, counted_on__lt=item.counted_on)
               .order_by("-counted_on").first())
    return render(request, "space/headcount_check.html", {
        "item": item, "earlier": earlier, "can_open_space": can_use(request.user, "space")})


def _recordable(user, prop):
    mine = {o.pk for o in liaison.occupiers_for(user)}
    editable = liaison.editable_for(user)
    return [h.occupier for h in summary.holdings(prop) if h.occupier.pk in mine and h.occupier.pk in editable]


@_contact_only
def request_new(request, pk):
    """A property liaison asks the estates team for something that opens a case, such as a space request."""
    from apps.cases import requests as asks

    prop = get_object_or_404(liaison.buildings_for(request.user), pk=pk)
    recordable = _recordable(request.user, prop)
    types = asks.department_types()
    if not recordable or not types.exists():
        raise Http404
    form = asks.RequestForm(request.POST or None, request.FILES or None, types=types)
    if request.method == "POST" and form.is_valid():
        occupier = next((o for o in recordable if str(o.pk) == request.POST.get("occupier")), recordable[0])
        name = request.user.get_full_name() or request.user.username
        case = asks.submit(form, received="dept", who=f"{name} ({occupier.name})", prop=prop, occupier=occupier,
                           user=request.user)
        messages.success(request, _("Request sent. Your reference is %(ref)s.") % {"ref": case.display_reference})
        return redirect("occupier:building", pk=prop.pk)
    return render(request, "space/liaison_request.html", {"object": prop, "form": form, "occupiers": recordable})


@_contact_only
def request_detail(request, pk):
    from apps.cases import requests as asks

    case = get_object_or_404(asks.department_cases(request.user), pk=pk)
    return render(request, "space/liaison_request_detail.html", {
        "case": case, "progress": asks.progress(case), "documents": asks.shared_documents(case),
        "doc_url": "occupier:request-document"})


@_contact_only
def request_document(request, pk, doc):
    from django.http import FileResponse

    from apps.cases import requests as asks

    case = get_object_or_404(asks.department_cases(request.user), pk=pk)
    item = get_object_or_404(asks.shared_documents(case), pk=doc)
    return FileResponse(item.file.open("rb"), as_attachment=True,
                        filename=item.original_filename or item.file.name.rsplit("/", 1)[-1])


def _own_building(request, pk):
    """A building this liaison may record figures for, and the occupiers they may record them for."""
    prop = get_object_or_404(liaison.buildings_for(request.user), pk=pk)
    recordable = _recordable(request.user, prop)
    if not recordable:
        raise Http404
    return prop, recordable


def _chosen(recordable, value):
    return next((o for o in recordable if str(o.pk) == str(value)), recordable[0])


@_contact_only
def count(request, pk):
    """An occupancy survey count, made on a phone while walking round: people present in a space right now."""
    from django.utils import timezone

    prop, recordable = _own_building(request, pk)
    ids = {o.pk for o in recordable}
    spaces = department.spaces_held(prop, ids)
    errors = []
    if request.method == "POST":
        occupier = _chosen(recordable, request.POST.get("occupier"))
        space = next((s for s in spaces if str(s.pk) == request.POST.get("space")), None)
        try:
            present = int(request.POST.get("present", ""))
            if present < 0:
                raise ValueError
        except ValueError:
            errors.append(_("Enter the number of people present, as a whole number."))
        when = timezone.now()
        text = request.POST.get("counted_at", "").strip()
        if text:
            try:
                from datetime import datetime

                when = timezone.make_aware(datetime.fromisoformat(text))
                if when > timezone.now() + timedelta(minutes=5):
                    errors.append(_("The time cannot be in the future."))
            except ValueError:
                errors.append(_("Enter the date and time of the count."))
        if not errors:
            OccupancyCount.objects.create(
                building=prop, space=space, occupier=occupier, counted_at=when, present=present,
                places=department.places_for(prop, occupier, space), from_department=True,
                notes=request.POST.get("notes", "").strip()[:255], created_by=request.user)
            messages.success(request, _("Count recorded: %(n)s people.") % {"n": present})
            return redirect("occupier:count", pk=prop.pk)
    recent = (OccupancyCount.objects.filter(building=prop, occupier_id__in=ids)
              .select_related("space", "occupier")[:15])
    return render(request, "space/liaison_count.html", {
        "object": prop, "occupiers": recordable, "spaces": spaces, "errors": errors, "recent": recent,
        "summaries": department.count_summaries(prop, ids), "days": department.SURVEY_DAYS})


@_contact_only
def public_use(request, pk):
    """Public use figures for a building (visits, bookings, hours used), from the department that runs it."""
    prop, recordable = _own_building(request, pk)
    measures = UseMeasure.objects.filter(active=True)
    errors, values = [], request.POST if request.method == "POST" else {}
    if request.method == "POST":
        measure = measures.filter(pk=request.POST.get("measure") or 0).first()
        if measure is None:
            errors.append(_("Choose what you are giving a figure for."))
        try:
            start = date.fromisoformat(request.POST.get("period_start", ""))
            end = date.fromisoformat(request.POST.get("period_end", ""))
            if end < start:
                errors.append(_("The period must end after it starts."))
            if end > date.today():
                errors.append(_("The period cannot end in the future."))
        except ValueError:
            errors.append(_("Enter the start and end of the period."))
        figures = []
        for name in ("value", "available"):
            text = request.POST.get(name, "").strip().replace(",", "")
            try:
                figure = Decimal(text) if text else None
                if figure is not None and figure < 0:
                    raise InvalidOperation
            except InvalidOperation:
                errors.append(_("Enter figures as numbers."))
                figure = None
            figures.append(figure)
        if figures[0] is None and not errors:
            errors.append(_("Enter the figure."))
        if not errors:
            occupier = _chosen(recordable, request.POST.get("occupier"))
            name = request.user.get_full_name() or request.user.get_username()
            UseFigure.objects.update_or_create(
                building=prop, measure=measure, period_start=start,
                defaults={"period_end": end, "value": figures[0], "available": figures[1],
                          "source": _("Entered by %(name)s for %(occupier)s") % {"name": name,
                                                                                  "occupier": occupier.name},
                          "from_department": True, "checked_by": None, "checked_on": None})
            messages.success(request, _("Figure recorded. Your estates contact will check it."))
            return redirect("occupier:building", pk=prop.pk)
    return render(request, "space/liaison_use.html", {
        "object": prop, "occupiers": recordable, "measures": measures, "errors": errors, "values": values,
        "figures": UseFigure.objects.filter(building=prop).select_related("measure")[:20]})


@_contact_only
def confirm(request, pk):
    """The yearly confirmation: is what PHAEMA holds for this building still right?"""
    prop, recordable = _own_building(request, pk)
    due = [o for o, b in department.due_for(request.user) if b.pk == prop.pk]
    year = department.current_year()
    if request.method == "POST":
        occupier = next((o for o in due if str(o.pk) == request.POST.get("occupier")), None)
        answer = request.POST.get("answer")
        changes = request.POST.get("changes", "").strip()
        error = None
        if occupier is None:
            raise Http404
        if answer not in YearlyConfirmation.Answer.values:
            error = _("Choose whether the details are still right.")
        elif answer == YearlyConfirmation.Answer.CHANGES and not changes:
            error = _("Say what has changed.")
        if error:
            messages.error(request, error)
            return redirect("occupier:confirm", pk=prop.pk)
        YearlyConfirmation.objects.create(
            occupier=occupier, building=prop, year_starting=year, answer=answer,
            changes=changes if answer == YearlyConfirmation.Answer.CHANGES else "", confirmed_by=request.user,
            created_by=request.user)
        if answer == YearlyConfirmation.Answer.CHANGES:
            messages.success(request, _("Thank you. Your estates contact will look at the changes and reply."))
        else:
            messages.success(request, _("Thank you for confirming."))
        return redirect("occupier:building", pk=prop.pk)
    mine = {o.pk for o in liaison.occupiers_for(request.user)}
    return render(request, "space/liaison_confirm.html", {
        "object": prop, "due": due, "year_label": department.financial_year_label(year),
        "holdings": [h for h in summary.holdings(prop) if h.occupier.pk in mine],
        "surveyor": prop.managing_surveyor})


@login_required
def use_check(request, pk):
    """The managing surveyor (or an administrator) checks a public use figure a department entered."""
    from apps.core.access import can_use
    from apps.core.roles import is_administrator

    item = get_object_or_404(UseFigure.objects.select_related("building", "measure", "created_by"), pk=pk,
                             from_department=True)
    if not (is_administrator(request.user) or item.building.managing_surveyor_id == request.user.pk):
        raise Http404
    if request.method == "POST":
        item.checked_by, item.checked_on = request.user, date.today()
        item.save(update_fields=["checked_by", "checked_on", "updated_at"])
        messages.success(request, _("Figure marked as checked."))
        if can_use(request.user, "space"):
            return redirect("space:building", pk=item.building_id)
        return redirect(item.building.get_absolute_url())
    earlier = (UseFigure.objects.filter(building=item.building, measure=item.measure,
                                        period_start__lt=item.period_start).order_by("-period_start").first())
    return render(request, "space/use_check.html", {"item": item, "earlier": earlier})


@login_required
def confirmation(request, pk):
    """A department's yearly confirmation; where it reports changes, the managing surveyor replies and marks it
    dealt with."""
    from apps.core.access import can_use
    from apps.core.roles import is_administrator

    item = get_object_or_404(YearlyConfirmation.objects.select_related("building", "occupier", "confirmed_by",
                                                                       "dealt_with_by"), pk=pk)
    may_act = is_administrator(request.user) or item.building.managing_surveyor_id == request.user.pk
    if not (may_act or can_use(request.user, "space")):
        raise Http404
    if request.method == "POST":
        if not may_act or not item.needs_action:
            raise Http404
        item.reply = request.POST.get("reply", "").strip()
        item.dealt_with_by, item.dealt_with_on = request.user, date.today()
        item.save(update_fields=["reply", "dealt_with_by", "dealt_with_on", "updated_at"])
        messages.success(request, _("Marked as dealt with. The department can see your reply."))
        return redirect("space:confirmation", pk=item.pk)
    return render(request, "space/confirmation.html", {
        "item": item, "may_act": may_act and item.needs_action,
        "can_open_space": can_use(request.user, "space")})


@_contact_only
def meter_reading(request, pk):
    """A meter reading, sent from a phone while standing at the meter. Counts at once; the managing surveyor checks
    it."""
    from apps.energy import department as energy
    from apps.energy import readings
    from apps.energy.models import MeterReading

    prop, _recordable = _own_building(request, pk)
    if not energy.takes_readings():
        raise Http404
    meters = energy.meters(prop)
    if not meters:
        raise Http404
    for m in meters:
        m.last = m.readings.order_by("-read_on").first()
    errors, value, chosen, read_on = [], "", "", date.today().isoformat()
    if request.method == "POST":
        chosen = request.POST.get("meter", "")
        meter = next((m for m in meters if str(m.pk) == chosen), None)
        value = request.POST.get("value", "").strip().replace(",", "")
        read_on = request.POST.get("read_on", "").strip() or date.today().isoformat()
        if meter is None:
            errors.append(_("Choose the meter."))
        try:
            amount = Decimal(value)
            if amount < 0:
                raise InvalidOperation
        except InvalidOperation:
            errors.append(_("Enter the reading as a number."))
        try:
            day = date.fromisoformat(read_on)
            if day > date.today():
                errors.append(_("The date cannot be in the future."))
        except ValueError:
            errors.append(_("Enter the date the meter was read."))
        if not errors and meter.readings.filter(read_on=day).exists():
            errors.append(_("There is already a reading for that meter on that day."))
        if not errors:
            MeterReading.objects.create(meter=meter, read_on=day, value=amount, from_department=True,
                                        entered_by=request.user, created_by=request.user,
                                        notes=request.POST.get("notes", "").strip()[:200])
            backwards = readings.rebuild(meter)
            if backwards:
                messages.success(request, _("Reading sent. It is lower than the one before, so your estates contact "
                                            "will look at it."))
            else:
                messages.success(request, _("Reading sent."))
            return redirect("occupier:meter-reading", pk=prop.pk)
    return render(request, "space/liaison_meter_reading.html", {
        "object": prop, "meters": meters, "errors": errors, "value": value, "chosen": chosen, "read_on": read_on})
