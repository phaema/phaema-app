# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lease events: the list, each event's page with its action, the calendar feed and rent schedule changes."""
from datetime import date, datetime, timedelta
from datetime import timezone as dt_timezone

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST
from django.views.generic import ListView

from apps.core import find, places
from apps.core.levels import can_change_agreement, can_record_outcome
from apps.core.roles import can_edit, has_role
from apps.core.tables import sortable
from apps.core.whose import WhoseMixin
from apps.reports.mixins import ExportMixin

from . import forms as f
from . import workflow
from .models import CalendarFeed, Lease, LeaseEvent, RentScheduleEntry

COLUMNS = {
    "due": (_("Due"), ["due_date", "pk"], False),
    "event": (_("Event"), ["event_type", "due_date"], False),
    "lease": (_("Agreement"), ["lease__reference", "due_date"], False),
    "assigned": (_("Assigned to"), ["assigned_to__first_name", "assigned_to__username", "due_date"], False),
    "status": (_("Status"), ["status", "due_date"], False),
}
WINDOWS = [("overdue", _("Overdue")), ("30", _("Due within 30 days")), ("90", _("Due within 3 months")),
           ("183", _("Due within 6 months")), ("365", _("Due within 12 months"))]
STATUS_FILTERS = [("open", _("To do or in progress")), ("done", _("Completed")), ("lapsed", _("Lapsed")),
                  ("all", _("All"))]


class EventListView(LoginRequiredMixin, WhoseMixin, ExportMixin, ListView):
    model = LeaseEvent
    export_dataset, export_title = "events", "Lease events"
    paginate_by = 50
    template_name = "leases/event_list.html"

    def mine(self, user):
        """Given to them, or given to nobody on a property they manage."""
        return Q(assigned_to=user) | Q(assigned_to__isnull=True, lease__properties__managing_surveyor=user)

    def get_queryset(self):
        get = self.request.GET
        qs = LeaseEvent.objects.select_related("lease", "lease__counterparty", "assigned_to")
        status = get.get("status", "open")
        if status == "open":
            qs = qs.filter(status__in=workflow.OPEN)
        elif status in ("done", "lapsed"):
            qs = qs.filter(status=status)
        if get.get("type"):
            qs = qs.filter(event_type=get["type"])
        from . import events as summary

        if get.get("security") in summary.SECURITY_GROUPS:  # the dashboard's split of lease expiries
            qs = qs.filter(lease__security_of_tenure__in=summary.SECURITY_GROUPS[get["security"]])
            if get.get("type") == LeaseEvent.EventType.EXPIRY and get.get("status", "open") == "open":
                qs = qs.exclude(lease__status=Lease.Status.HOLDING_OVER)  # as the dashboard counts them
        if get.get("essence"):
            qs = qs.filter(event_type=LeaseEvent.EventType.REVIEW, lease__time_of_essence=True)
        who = get.get("assigned", "")
        if who == "me":
            qs = qs.filter(assigned_to=self.request.user)
        elif who == "none":
            qs = qs.filter(assigned_to__isnull=True)
        elif who.isdigit():
            qs = qs.filter(assigned_to_id=int(who))
        qs = places.apply(qs, get, self.request.user, "lease__properties")
        window, today = get.get("window", ""), date.today()
        if window == "overdue":
            qs = qs.filter(due_date__lt=today, status__in=workflow.OPEN)
        elif window.isdigit():
            qs = qs.filter(due_date__gte=today, due_date__lte=today + timedelta(days=int(window)))
        q = get.get("q", "").strip()
        if q:
            qs = qs.filter(find.words(q, *find.EVENT)).distinct()
        qs = self.only_mine(qs)
        ordering, self.headings = sortable(self.request, COLUMNS, "due")
        return qs.order_by(*ordering)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        get = self.request.GET
        officers = f.officer_choices()
        from . import events as summary

        ctx.update({
            "q": get.get("q", ""),
            "filters": [
                ("status", _("Status"), STATUS_FILTERS, get.get("status", "open"), False),
                ("type", _("Event"), LeaseEvent.EventType.choices, get.get("type", ""), True),
                ("window", _("When"), WINDOWS, get.get("window", ""), True),
                ("security", _("1954 Act"), [(k, label) for k, label, _v in summary.EXPIRY_SPLIT],
                 get.get("security", ""), True),
                ("essence", _("Time is of the essence"), [("1", _("Yes"))], get.get("essence", ""), True),
                ("assigned", _("Assigned to"), [("me", _("Me")), ("none", _("Nobody"))]
                 + [(str(u.pk), u.get_full_name() or u.username) for u in officers], get.get("assigned", ""), True),
                *places.filters(get),
            ],
            "headings": self.headings,
            "today": date.today(),
        })
        params = get.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


def _index_calculation(event):
    """The index-linked rent for a review event, or None when the agreement is not index-linked."""
    if event.event_type != LeaseEvent.EventType.REVIEW or not event.lease.is_index_linked:
        return None
    from . import indexation

    return indexation.calculate(event.lease, event.due_date)


def _outcome_form(event, data=None, calc=None):
    initial = {}
    if event.event_type == LeaseEvent.EventType.REVIEW:
        nxt = workflow.suggested_next_review(event)
        initial = {"new_rent": event.lease.annual_rent, "effective_from": event.due_date, "next_review_date": nxt}
        if calc is not None and calc.ok:
            initial.update(new_rent=calc.new_rent, notes=f"Index applied: {calc.summary()}.")
        return f.ReviewOutcomeForm(data, initial=initial, lease=event.lease,
                                   calculated=calc.new_rent if calc is not None and calc.ok else None)
    if event.event_type in (LeaseEvent.EventType.BREAK, LeaseEvent.EventType.BREAK_NOTICE):
        return f.BreakOutcomeForm(data, event=event)
    if event.event_type == LeaseEvent.EventType.EXPIRY:
        return f.ExpiryOutcomeForm(data)
    return f.OtherOutcomeForm(data)


@login_required
def event_detail(request, pk):
    event = get_object_or_404(LeaseEvent.objects.select_related("lease", "lease__counterparty", "assigned_to",
                                                                "completed_by"), pk=pk)
    editable = can_edit(request.user, event)
    calc = _index_calculation(event) if event.is_open else None
    may_record = can_record_outcome(request.user, event)
    outcome_form = _outcome_form(event, calc=calc) if may_record and event.is_open else None
    edit_form = f.EventEditForm(instance=event) if editable and event.is_open else None

    if request.method == "POST":
        if not (editable or may_record):
            raise PermissionDenied
        if "save_details" in request.POST and editable:
            edit_form = f.EventEditForm(request.POST, instance=event)
            if edit_form.is_valid():
                edit_form.save()
                messages.success(request, _("Event updated."))
                return redirect(event)
        elif "record_outcome" in request.POST and event.is_open:
            if not may_record:
                raise PermissionDenied
            from apps.cases.workflow import event_blocked

            blocked = event_blocked(event)
            outcome_form = _outcome_form(event, request.POST, calc=calc)
            if blocked:
                messages.error(request, _("Case %(ref)s needs the supervisor's approval before the outcome is "
                                          "recorded. Ask for approval on the case.") % {"ref": blocked.display_reference})
            elif outcome_form.is_valid():
                d = outcome_form.cleaned_data
                if event.event_type == LeaseEvent.EventType.REVIEW:
                    workflow.complete_review(event, request.user, d["new_rent"], d["effective_from"],
                                             d["next_review_date"], d["notes"],
                                             index_month=calc.review_month if calc is not None and calc.ok else None)
                elif event.event_type in (LeaseEvent.EventType.BREAK, LeaseEvent.EventType.BREAK_NOTICE):
                    workflow.complete_break(event, request.user, d["outcome"], d["notes"])
                elif event.event_type == LeaseEvent.EventType.EXPIRY:
                    workflow.complete_expiry(event, request.user, d["outcome"], d["end_date"], d["notes"])
                else:
                    workflow.complete_other(event, request.user, d["status"], d["notes"])
                messages.success(request, _("Outcome recorded."))
                return redirect(event.lease)
    return render(request, "leases/event_detail.html", {
        "event": event, "editable": editable, "may_record": may_record, "outcome_form": outcome_form, "edit_form": edit_form,
        "rag": event.rag(), "blocked_case": _blocked(event), "index": calc,
    })


def _blocked(event):
    from apps.cases.workflow import event_blocked

    return event_blocked(event) if event.is_open else None


@login_required
def event_add(request, lease_pk):
    lease = get_object_or_404(Lease, pk=lease_pk)
    if not can_edit(request.user, lease):
        raise PermissionDenied
    form = f.NewEventForm(request.POST or None, initial={"assigned_to": workflow.default_assignee(lease)})
    if request.method == "POST" and form.is_valid():
        event = form.save(commit=False)
        event.lease, event.event_type = lease, LeaseEvent.EventType.OTHER
        event.save()
        messages.success(request, _("Event added."))
        return redirect(lease)
    return render(request, "leases/event_add.html", {"lease": lease, "form": form})


# ---------------------------------------------------------------- rent schedule

@login_required
def rent_step_add(request, lease_pk):
    lease = get_object_or_404(Lease, pk=lease_pk)
    if not can_change_agreement(request.user, lease):
        raise PermissionDenied
    form = f.RentStepForm(request.POST or None, lease=lease, initial={"reason": RentScheduleEntry.Reason.STEP})
    if request.method == "POST" and form.is_valid():
        entry = form.save(commit=False)
        entry.lease = lease
        entry.save()
        messages.success(request, _("Rent schedule updated."))
        return redirect(lease)
    return render(request, "leases/rent_step_add.html", {"lease": lease, "form": form})


@login_required
@require_POST
def rent_step_delete(request, pk):
    entry = get_object_or_404(RentScheduleEntry, pk=pk)
    if not can_change_agreement(request.user, entry.lease):
        raise PermissionDenied
    if entry.lease.rent_schedule.count() == 1:
        messages.error(request, _("A lease must keep at least one rent. Change it instead."))
    else:
        entry.delete()
        messages.success(request, _("Rent schedule entry removed."))
    return redirect(entry.lease)


# ---------------------------------------------------------------- calendar (iCalendar feed)

@login_required
def calendar_settings(request):
    from apps.core import keydates

    feed, _created = CalendarFeed.objects.get_or_create(user=request.user)
    if request.method == "POST":
        if "regenerate" in request.POST:
            feed.regenerate()
            messages.success(request, _("A new calendar address has been made. The old one no longer works."))
        else:
            feed.include_all = request.POST.get("include_all") == "1"
            feed.kinds = [k for k in keydates.KINDS if request.POST.get(f"kind_{k}") == "1"] or ["events"]
            feed.save(update_fields=["include_all", "kinds"])
            messages.success(request, _("Calendar settings saved."))
        return redirect("leases:calendar")
    url = request.build_absolute_uri(f"/calendar/{feed.token}.ics")
    chosen = feed.kinds or ["events"]
    kinds = [(k, _(label), k in chosen) for k, label in keydates.KINDS.items()]
    return render(request, "leases/calendar.html", {"feed": feed, "feed_url": url, "kinds": kinds,
                                                    "webcal_url": url.replace("https://", "webcal://", 1)
                                                    .replace("http://", "webcal://", 1)})


def _ics_escape(text):
    return (str(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n"))


def _fold(line):
    """iCalendar lines must be folded at 75 octets."""
    data = line.encode("utf-8")
    if len(data) <= 75:
        return line
    parts, current = [], b""
    for ch in line:
        b = ch.encode("utf-8")
        if len(current) + len(b) > (75 if not parts else 74):
            parts.append(current.decode("utf-8"))
            current = b""
        current += b
    parts.append(current.decode("utf-8"))
    return "\r\n ".join(parts)


def calendar_feed(request, token):
    """Read-only iCalendar feed of the person's key dates. The token in the address acts as the password."""
    from apps.core.keydates import key_dates
    from apps.core.outside import access_ended

    feed = get_object_or_404(CalendarFeed.objects.select_related("user"), token=token)
    user = feed.user
    if not user.is_active or access_ended(user) or not has_role(user):
        return HttpResponse(status=404)
    dates = key_dates(user, include_all=feed.include_all, kinds=feed.kinds or ["events"], limit=2000)
    stamp = datetime.now(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    host = request.get_host()
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//PHAEMA//Key dates//EN", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", f"X-WR-CALNAME:{_ics_escape('PHAEMA')}"]
    for k in dates:
        url = request.build_absolute_uri(k.path)
        uid = f"phaema-event-{k.key[6:]}" if k.key.startswith("event-") else f"phaema-{k.key}"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid}@{host}",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{k.on:%Y%m%d}",
            f"DTEND;VALUE=DATE:{k.on + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{_ics_escape(k.title)}",
            f"DESCRIPTION:{_ics_escape(f'{k.detail}. Open in PHAEMA: {url}' if k.detail else f'Open in PHAEMA: {url}')}",
            f"URL:{url}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    body = "\r\n".join(_fold(line) for line in lines) + "\r\n"
    response = HttpResponse(body, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = 'inline; filename="phaema-events.ics"'
    response["Cache-Control"] = "private, max-age=900"
    return response

