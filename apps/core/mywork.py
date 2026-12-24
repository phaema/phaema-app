# SPDX-License-Identifier: AGPL-3.0-or-later
"""A surveyor's own dashboard: what needs doing now, what is coming up, and the properties they manage."""
from dataclasses import dataclass
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.properties.models import Property

from .models import ModuleSettings, StaffProfile
from .roles import is_administrator

AHEAD = 90  # days counted as "coming up"


@dataclass
class Item:
    when: object
    kind: str
    area: str
    title: str
    url: str
    note: str = ""


def viewable(viewer):
    """People whose dashboard this user may see: themselves, the people they supervise, and anyone for
    administrators."""
    User = get_user_model()
    if is_administrator(viewer):
        return list(User.objects.filter(is_active=True, groups__name__in=["Surveyors", "Administrators"])
                    .distinct().order_by("first_name", "last_name", "username"))
    team = [p.user for p in StaffProfile.objects.filter(supervisor=viewer, user__is_active=True)
            .select_related("user").order_by("user__first_name", "user__username")]
    return [viewer, *[u for u in team if u.pk != viewer.pk]]


def property_ids(user):
    """Properties the surveyor manages, and every part of them (a surveyor who manages an estate manages its
    units)."""
    roots = list(Property.objects.filter(managing_surveyor=user).values_list("pk", flat=True))
    parts = _parts_of(roots)
    return set(roots).union(*parts.values()) if roots else set()


def _parts_of(roots):
    """{property id: ids of all its parts}, from one read of the property tree (one query, not one per property:
    on a county's estate My work had run over two hundred)."""
    children = {}
    for pk, parent in Property.objects.filter(parent__isnull=False).values_list("pk", "parent_id"):
        children.setdefault(parent, []).append(pk)
    found = {}
    for root in roots:
        ids, frontier = set(), [root]
        while frontier:
            frontier = [c for pk in frontier for c in children.get(pk, ()) if c not in ids and c != root]
            ids.update(frontier)
        found[root] = ids
    return found


def build(user, today=None, viewer=None):
    """`user` is whose work it is; `viewer` (default the same person) decides which modules appear, through their
    access areas."""
    from apps.cases.models import Case, CaseTask
    from apps.leases.models import Lease, LeaseEvent

    today = today or date.today()
    horizon = today + timedelta(days=AHEAD)
    from .access import ModulesForUser

    modules = ModulesForUser(ModuleSettings.load(), viewer or user)
    props = property_ids(user)
    now, ahead = [], []

    # Lease events assigned to them, or on their properties and assigned to nobody.
    events = (LeaseEvent.objects.filter(status__in=("open", "in_progress"), due_date__lte=horizon)
              .filter(Q(assigned_to=user) | Q(assigned_to__isnull=True, lease__properties__in=props))
              .exclude(due_date__lt=today, event_type__in=("break", "notice"))
              .select_related("lease").distinct())
    for e in events:
        title = e.display_title
        if e.time_of_essence:
            title = _("%(title)s (time is of the essence)") % {"title": title}
        item = Item(e.due_date, _("Lease event"), "leases", title, e.get_absolute_url(), e.lease.reference)
        (now if e.due_date < today else ahead).append(item)

    cases = list(Case.objects.filter(owner=user).exclude(status=Case.Status.CLOSED)
                 .select_related("case_type", "property", "lease").order_by("target_date", "pk"))
    for c in cases:
        if c.target_date and c.is_open and not c.decision_on:
            item = Item(c.target_date, _("Case target"), "cases", f"{c.display_reference} {c.title}",
                        c.get_absolute_url())
            if c.target_date < today:
                now.append(item)
            elif c.target_date <= horizon:
                ahead.append(item)
    for t in CaseTask.objects.filter(owner=user, done_on__isnull=True, due_date__isnull=False,
                                     due_date__lte=horizon, case__status__in=("open", "on_hold")).select_related("case"):
        item = Item(t.due_date, _("Case task"), "cases", t.description, t.case.get_absolute_url(),
                    t.case.display_reference)
        (now if t.due_date < today else ahead).append(item)

    # Strategy reviews falling due on their properties.
    from apps.properties.models import Property

    for p in Property.objects.filter(pk__in=props, purpose_review_date__isnull=False, purpose_review_date__lte=horizon,
                                     disposed_on__isnull=True):
        item = Item(p.purpose_review_date, _("Strategy review"), "estate", f"{p.reference} {p.name}",
                    p.get_absolute_url() + "#strategy", _("Review the holding purpose and asset strategy"))
        (now if p.purpose_review_date < today else ahead).append(item)

    # Estate strategy: stand-alone actions they own, and objectives they own with no status for 90 days.
    from apps.strategy.models import Action, Objective

    for a in Action.objects.filter(owner=user, project__isnull=True, case__isnull=True,
                                   status__in=("not_started", "in_progress"), target_date__isnull=False,
                                   target_date__lte=horizon).select_related("objective"):
        item = Item(a.target_date, _("Strategy action"), "estate", a.label, a.objective.get_absolute_url(),
                    str(a.objective))
        (now if a.target_date < today else ahead).append(item)
    for o in Objective.objects.filter(owner=user, strategy__status="adopted").exclude(reported_status="done") \
            .exclude(status_on__gte=today - timedelta(days=90)):
        now.append(Item(None, _("Strategy objective"), "estate", str(o), o.get_absolute_url(),
                        _("Report progress (none in the last 90 days)")))
    from apps.cases import visit as site_visit
    from apps.cases.models import SiteVisit

    visits = SiteVisit.objects.filter(visited_by=user).filter(
        Q(status="draft") | Q(answers__resolution="", answers__checks__gt="")).distinct()
    for sv in visits.select_related("case", "property"):
        if sv.status == "draft":
            now.append(Item(None, _("Site visit"), "case", f"{sv.case.display_reference} {sv.property.name}",
                            sv.get_absolute_url(), _("Visit of %(day)s not yet finished") % {
                                "day": sv.visited_on.strftime("%d %b %Y")}))
        else:
            left = len(site_visit.open_differences(sv))
            if left:
                now.append(Item(None, _("Site visit"), "case", f"{sv.case.display_reference} {sv.property.name}",
                                reverse("cases:visit-record", args=[sv.case_id, sv.pk]) + "#differences",
                                _("%(n)s difference(s) from the record to decide") % {"n": left}))
    from apps.strategy.models import HealthCheck

    for c in HealthCheck.objects.filter(lead=user, status="draft"):
        open_count = c.answers.filter(answer="").count()
        now.append(Item(None, _("Health check"), "estate", str(c), c.get_absolute_url(),
                        _("%(n)s questions still to answer") % {"n": open_count} if open_count
                        else _("All answered: finish the check")))

    # Projects: tasks they own, and the projects they lead or are on (only those the viewer may see).
    from apps.projects import rules as project_rules
    from apps.projects.models import ProjectTask

    seen = project_rules.visible(viewer or user)
    for t in ProjectTask.objects.filter(owner=user, done_on__isnull=True, due_date__isnull=False, due_date__lte=horizon,
                                        project__status__in=("active", "paused"), project__in=seen
                                        ).select_related("project"):
        item = Item(t.due_date, _("Project task"), "cases", t.description, t.project.get_absolute_url(),
                    t.project.display_reference)
        (now if t.due_date < today else ahead).append(item)
    data_projects = list(seen.filter(Q(lead=user) | Q(members__user=user), status__in=("active", "paused"))
                         .distinct().select_related("project_type").prefetch_related("milestones"))
    for p in data_projects:
        for m in p.milestones.all():
            if m.actual_date is None and m.target_date and m.target_date <= horizon:
                item = Item(m.target_date, _("Milestone"), "cases", f"{p.display_reference} {m.name}",
                            p.get_absolute_url())
                (now if m.target_date < today else ahead).append(item)

    approvals = list(Case.objects.filter(approvals__status="pending", approvals__approver=user).distinct())
    for c in approvals:
        now.append(Item(None, _("Approve"), "cases", f"{c.display_reference} {c.title}", c.get_absolute_url(),
                        _("Waiting for your approval")))

    # Headcounts entered by departments for buildings this person manages, waiting to be checked.
    from apps.space.liaison_views import to_check

    for count in to_check(user)[:20]:
        now.append(Item(None, _("Headcount from a department to check"), "estate",
                        f"{count.building.reference} {count.occupier.name}: {count.people}",
                        reverse("space:headcount-check", args=[count.pk]), count.building.name))

    # Public use figures entered by departments, and changes reported in their yearly confirmation.
    from apps.space import department

    for figure in department.use_to_check(user)[:20]:
        now.append(Item(None, _("Public use figure from a department to check"), "estate",
                        f"{figure.building.reference} {figure.measure.name}: {figure.value:,.0f}",
                        reverse("space:use-check", args=[figure.pk]), figure.building.name))
    from apps.energy.department import to_check as readings_to_check

    for reading in readings_to_check(user)[:20]:
        now.append(Item(None, _("Meter reading from a department to check"), "estate",
                        f"{reading.meter.property.reference} {reading.meter.fuel.name}: {reading.value:,.0f}",
                        reverse("energy:reading-check", args=[reading.pk]), reading.meter.property.name))
    for answer in department.changes_to_deal_with(user)[:20]:
        now.append(Item(None, _("Changes reported by a department"), "estate",
                        f"{answer.building.reference} {answer.occupier.name}",
                        reverse("space:confirmation", args=[answer.pk]), answer.building.name))

    # Contact details for demands that tenants asked to change in the tenant portal: for the managing surveyor of
    # the property, or any administrator if no one manages it.
    from apps.portal.models import ContactChange

    waiting = ContactChange.objects.filter(status=ContactChange.Status.WAITING).select_related("lease")
    if not is_administrator(user):
        waiting = waiting.filter(lease__properties__managing_surveyor=user)
    for change in waiting.distinct()[:20]:
        now.append(Item(None, _("Contact change from a tenant to check"), "estate",
                        f"{change.lease.reference} {change.contact_name or change.email}",
                        reverse("admin:portal_contactchange_change", args=[change.pk]),
                        _("Asked in the tenant portal")))

    # Requests from the tenant portal or a council department that no one owns (no managing surveyor): administrators.
    if is_administrator(user):
        from apps.cases.models import Case

        for case in (Case.objects.filter(owner__isnull=True, status=Case.Status.OPEN,
                                         how_received__in=(Case.Received.PORTAL, Case.Received.DEPARTMENT))
                     .select_related("case_type")[:20]):
            now.append(Item(None, _("Request with no one to deal with it"), "cases",
                            f"{case.display_reference} {case.case_type.name}", case.get_absolute_url(),
                            case.get_how_received_display()))

    # Messages from tenants in the tenant portal, waiting for an answer (managing surveyor or their cover).
    if ModuleSettings.load().tenant_portal_enabled:
        from apps.portal.messaging import waiting_for

        for m in waiting_for(user)[:20]:
            now.append(Item(None, _("Message from a tenant"), "estate",
                            f"{m.lease.reference} {m.lease.counterparty.name}",
                            reverse("leases:messages", args=[m.lease_id]), m.account.name if m.account else ""))

    # Certificates tenants sent in the tenant portal, waiting to be checked.
    from .access import can_use

    if can_use(user, "compliance"):
        from apps.compliance.models import Certificate

        sent = Certificate.objects.filter(portal_account__isnull=False, checked_on__isnull=True).select_related(
            "requirement__kind", "requirement__property")
        if not is_administrator(user):
            sent = sent.filter(requirement__property__managing_surveyor=user)
        for cert in sent[:20]:
            prop = cert.requirement.property
            now.append(Item(None, _("Certificate from a tenant to check"), "estate",
                            f"{cert.requirement.kind.name}, {prop.name}",
                            reverse("compliance:property", args=[prop.pk]), cert.portal_account.name))

    # Repairs reported by tenants and council departments, waiting to be looked at.
    if can_use(user, "maintenance"):
        from apps.maintenance.reports import queue_for

        for report in queue_for(user)[:20]:
            now.append(Item(None, _("Repair report to look at"), "estate",
                            f"{report.reference} {report.property.name}: {report.location}",
                            reverse("maintenance:report", args=[report.pk]),
                            _("Someone may be at risk") if report.danger else report.get_source_display()))

    # API tokens the person made that end soon, so the other system does not stop without warning.
    if is_administrator(user):
        from .models import ApiToken

        for tok in ApiToken.objects.filter(created_by=user, revoked_at__isnull=True, expires_on__gte=today,
                                           expires_on__lte=today + timedelta(days=30)):
            ahead.append(Item(tok.expires_on, _("API token ends"), "estate", tok.name,
                              reverse("admin:core_apitoken_change", args=[tok.pk]),
                              _("Make a new token and give it to the other system before this date")))

    # Cases someone else owns that they are helping with, such as a legal officer's.
    helping = list(Case.objects.filter(contributors=user).exclude(owner=user).exclude(status=Case.Status.CLOSED)
                   .select_related("case_type", "property", "lease").order_by("target_date", "pk").distinct())
    data = {"today": today, "horizon": horizon, "cases": cases, "helping": helping,
            "open_cases": len(cases) + len(helping), "approvals": approvals,
            "property_count": len(props), "jobs": None, "compliance": None, "arrears": None}

    if modules.maintenance_enabled:
        from apps.maintenance.models import Job, PlannedTask
        from apps.maintenance.workflow import waiting_for

        jobs = list(Job.objects.filter(status__in=Job.OPEN).filter(Q(owner=user) | Q(property__in=props))
                    .select_related("property").distinct().order_by("target_date", "pk"))
        for j in jobs:
            if j.target_date and j.target_date < today:
                now.append(Item(j.target_date, _("Repair past target"), "buildings", j.title, j.get_absolute_url(),
                                j.property.reference))
        to_approve = list(waiting_for(user).select_related("property"))
        data["jobs_to_approve"] = len(to_approve)
        for job in to_approve:
            now.append(Item(None, _("Approve"), "buildings", job.title, job.get_absolute_url(),
                            _("Works order waiting for your approval")))
        for t in PlannedTask.objects.filter(active=True, property__in=props, next_due__lte=horizon) \
                .select_related("property"):
            item = Item(t.next_due, _("Statutory task") if t.statutory else _("Planned task"), "buildings", t.title,
                        t.get_absolute_url(), t.property.reference)
            (now if t.next_due < today else ahead).append(item)
        data["jobs"] = jobs

    if modules.compliance_enabled:
        from apps.compliance import workflow as compliance

        rows = compliance.statuses(compliance.requirements(property__in=props), today)
        problems = [(r, s) for r, s in rows if s[1] in ("Missing", "Expired", "Unsatisfactory", "Expires soon")]
        for r, s in problems:
            item = Item(r.latest.expires_on if r.latest else None, _("Certificate"), "buildings",
                        f"{r.kind.name}: {s[1].lower()}", r.get_absolute_url(), r.property.reference)
            (ahead if s[1] == "Expires soon" else now).append(item)
        data["compliance"] = {"total": len(rows), "problems": len(problems),
                              "valid": sum(1 for _r, s in rows if s[1] in ("Valid", "Actions open"))}

    if modules.valuation_enabled:
        from apps.valuations.models import AuditReview, Valuation

        assigned = list(Valuation.objects.filter(valuer__user=user).exclude(status="accepted").select_related("property"))
        audits = list(AuditReview.objects.filter(assigned_to=user, status="open").select_related("valuation__property"))
        data["valuations"] = {"mine": len(assigned), "audits": len(audits)}
        for v in assigned:
            ahead.append(Item(v.valuation_date, _("Valuation"), "estate", f"{v.property.reference} {v.property.name}",
                              v.get_absolute_url(), v.get_status_display()))
        for a in audits:
            now.append(Item(None, _("Audit query"), "estate", a.valuation.property.name,
                            a.valuation.get_absolute_url(), _("To answer")))

    if modules.rent_ledger_enabled:
        from apps.ledger import billing

        leases = Lease.objects.filter(properties__in=props).distinct()
        accounts = billing.overdue_accounts(today, leases)
        data["arrears"] = accounts[:10]
        data["arrears_total"] = sum((a.overdue for a in accounts), 0)

    if (viewer or user) == user and not props and _runs_finance(user):
        data["finance"] = _finance(user, today, horizon, now, ahead)

    key = lambda i: (i.when is not None, i.when or today)  # noqa: E731 - undated items (approvals) first
    data["now"], data["ahead"] = sorted(now, key=key), sorted(ahead, key=key)
    data["properties"] = _properties(user)
    data["projects"] = data_projects
    return data


def _runs_finance(user):
    """A finance officer: sees the whole rent ledger and can raise rent, and is not in Estates. A surveyor or head of
    estates in both areas keeps the surveyor's dashboard, even while they manage no properties. An administrator has
    the same figures on the Whole estate tab."""
    from .access import can_do_finance, scope, works_a_patch

    return (not is_administrator(user) and can_do_finance(user) and not works_a_patch(user)
            and scope(user, "ledger") == "full")


def _finance(user, today, horizon, now, ahead):
    """The finance officer's figures, and what they have to do added to the two lists."""
    from django.db.models import Count, Max, Sum

    from apps.ledger import billing, creditcontrol, finance
    from apps.ledger.models import DemandRun

    from .access import scope

    accounts = billing.overdue_accounts(today)
    dues = creditcontrol.due_actions(today, accounts=accounts)
    if dues:
        now.append(Item(None, _("Credit control"), "money", _("Accounts to chase: %(n)s") % {"n": len(dues)},
                        reverse("ledger:credit-control"), _("The next letter or step is due")))
    raised_to = DemandRun.objects.aggregate(d=Max("due_to"))["d"]
    if raised_to is None:
        now.append(Item(None, _("Rent"), "money", _("Raise the first rent"), reverse("ledger:run-new"),
                        _("No rent has been raised in PHAEMA yet")))
    elif raised_to < horizon:
        item = Item(raised_to + timedelta(days=1), _("Rent"), "money", _("Raise rent for the next period"),
                    reverse("ledger:run-new"),
                    _("Raised so far: payments due up to %(day)s") % {"day": f"{raised_to:%d %b %Y}"})
        (now if item.when <= today else ahead).append(item)
    if scope(user, "servicecharges") == "full":
        from apps.servicecharges.deadlines import upcoming

        for d in upcoming(today, window=AHEAD):
            item = Item(d.due, _("Service charge"), "money", d.what, (d.year or d.schedule).get_absolute_url(),
                        d.schedule.name)
            (now if d.due < today else ahead).append(item)
    arrears = billing.arrears_summary(today, rows=accounts)
    return {"dues": dues[:10], "dues_count": len(dues), "overdue": arrears["total"], "overdue_count": arrears["count"],
            "waiting": finance.unexported().aggregate(n=Count("pk"), t=Sum("gross")),
            "collection": billing.collection(today)}


def _properties(user):
    """The properties they manage directly, with what is let and the rent."""
    from apps.leases.events import live
    from apps.leases.models import Lease

    props = list(Property.objects.filter(managing_surveyor=user).order_by("reference")[:60])
    parts = _parts_of([p.pk for p in props])
    every = {pk for p in props for pk in (p.pk, *parts[p.pk])}
    # Each let agreement and the properties it covers, in one query.
    covers, rents = {}, {}
    for lease_id, prop_id, rent in (Lease.properties.through.objects.filter(
            property_id__in=every, lease__in=live().filter(direction=Lease.Direction.OUT))
            .values_list("lease_id", "property_id", "lease__annual_rent")):
        covers.setdefault(prop_id, set()).add(lease_id)
        rents[lease_id] = rent or 0
    rows = []
    for p in props:
        leases = set().union(*(covers.get(pk, set()) for pk in (p.pk, *parts[p.pk])))
        rows.append({"property": p, "parts": len(parts[p.pk]), "leases": len(leases),
                     "rent": sum((rents[i] for i in leases), 0)})
    return rows
