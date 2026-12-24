# SPDX-License-Identifier: AGPL-3.0-or-later
"""Portfolio managers: what a portfolio holds, who works on it, and what its departments are asking for.

A portfolio manager is a designation, not a role. They report on the portfolio and are the contact for the departments
it serves, while other surveyors manage the properties. They see the portfolio's rent (access.patch_property_ids) and
cannot change anything they could not change before."""
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Q

from .models import Portfolio, Property

AHEAD = 365  # days of key dates


def led_by(people):
    """Portfolios these people are portfolio manager or deputy for."""
    return Portfolio.objects.filter(Q(manager__in=people) | Q(deputy__in=people), active=True).distinct()


def leads(user, portfolio):
    """Portfolio manager or deputy, or covering today for someone who is."""
    from apps.core.access import covering

    if user.pk is None or not portfolio.active:
        return False
    return bool({portfolio.manager_id, portfolio.deputy_id} & ({user.pk} | covering(user)))


def _tree():
    """{property id: (parent id, portfolio id, managing surveyor id)}, in one query."""
    return {pk: rest for pk, *rest in Property.objects.values_list("pk", "parent_id", "portfolio_id", "managing_surveyor_id")}


def _nearest(tree, pk, position):
    """The value set on the property, or else on the nearest property it is part of."""
    seen = set()
    while pk in tree and pk not in seen:
        if tree[pk][position]:
            return tree[pk][position]
        seen.add(pk)
        pk = tree[pk][0]
    return None


def property_ids(portfolios, tree=None):
    """Every property in these portfolios. A part with no portfolio of its own is in that of what it is part of."""
    wanted = {p.pk for p in portfolios}
    if not wanted:
        return set()
    tree = tree if tree is not None else _tree()
    return {pk for pk in tree if _nearest(tree, pk, 1) in wanted}


def departments(portfolio):
    """The departments served and every team within them."""
    found = {}
    for department in portfolio.departments.filter(active=True):
        for member in department.family():
            found[member.pk] = member
    return list(found.values())


def for_occupiers(occupiers):
    """Portfolios that serve these departments, or a department they are part of: whom to contact."""
    ids = set()
    for occupier in occupiers:
        while occupier is not None and occupier.pk not in ids:
            ids.add(occupier.pk)
            occupier = occupier.parent
    return list(Portfolio.objects.filter(departments__in=ids, active=True, manager__is_active=True)
                .select_related("manager", "deputy").distinct())


def asked(portfolio, user):
    """(requests still open, repair reports nobody has answered) from the departments the portfolio serves."""
    from apps.cases.models import Case
    from apps.core.access import can_use

    served = departments(portfolio)
    if not served:
        return [], []
    cases = (Case.objects.filter(occupier__in=served, how_received=Case.Received.DEPARTMENT)
             .exclude(status=Case.Status.CLOSED).select_related("occupier", "property", "owner", "case_type")
             .order_by("received_on", "pk"))
    reports = []
    if can_use(user, "maintenance"):
        from apps.maintenance.models import RepairReport

        reports = list(RepairReport.objects.filter(occupier__in=served, status=RepairReport.Status.NEW)
                       .select_related("occupier", "property__managing_surveyor").order_by("created_at"))
    return list(cases), reports


@dataclass
class Worker:
    person: object
    properties: int = 0
    cases: int = 0
    jobs: int = 0
    overdue: int = 0


@dataclass
class Picture:
    portfolio: Portfolio
    today: date
    properties: list = field(default_factory=list)
    vacant: int = 0
    lettings: int = 0
    rent: Decimal = Decimal("0")
    held: int = 0
    paid: Decimal | None = None  # None: this person does not see rents payable for the whole portfolio
    arrears: dict | None = None
    workers: list = field(default_factory=list)
    dates: list = field(default_factory=list)
    overdue: int = 0
    cases: list = field(default_factory=list)
    requests: list = field(default_factory=list)
    reports: list = field(default_factory=list)
    jobs: list | None = None
    certificates: dict | None = None
    problems: list = field(default_factory=list)
    energy: object = None
    projects: list = field(default_factory=list)
    departments: list = field(default_factory=list)


def gather(portfolio, user, today=None):
    from django.contrib.auth import get_user_model

    from apps.cases.models import Case
    from apps.core import access
    from apps.leases.events import live
    from apps.leases.models import Lease, LeaseEvent
    from apps.projects import rules

    today = today or date.today()
    tree = _tree()
    ids = property_ids([portfolio], tree)
    whose = {pk: _nearest(tree, pk, 2) for pk in ids}
    p = Picture(portfolio, today, departments=list(portfolio.departments.filter(active=True)))
    p.properties = list(Property.objects.filter(pk__in=ids).defer("boundary").select_related("managing_surveyor", "parent")
                        .order_by("reference"))
    p.vacant = sum(1 for x in p.properties if x.occupation == Property.Occupation.VACANT)

    leases = live().filter(pk__in=Lease.objects.filter(properties__in=ids).values("pk"))
    let = list(leases.filter(direction=Lease.Direction.OUT).values_list("annual_rent", flat=True))
    p.lettings, p.rent = len(let), sum((r or 0 for r in let), Decimal("0"))
    held = list(leases.filter(direction=Lease.Direction.IN).values_list("annual_rent", flat=True))
    p.held = len(held)
    mine = leads(user, portfolio)
    if access.sees_all_payable(user) or mine:
        p.paid = sum((r or 0 for r in held), Decimal("0"))
    reach = access.scope(user, "ledger")
    if reach == "full" or (reach == "patch" and mine):
        from apps.ledger import billing

        p.arrears = billing.arrears_summary(today, leases=leases.filter(direction=Lease.Direction.OUT))

    # Key dates: what is overdue, and the next year. Break and notice dates that have passed have lapsed.
    p.dates = list(LeaseEvent.objects.filter(lease__in=leases, status__in=("open", "in_progress"),
                                             due_date__lte=today + timedelta(days=AHEAD))
                   .exclude(due_date__lt=today, event_type__in=("break", "notice"))
                   .select_related("lease__counterparty", "assigned_to").prefetch_related("lease__properties"))
    p.overdue = sum(1 for e in p.dates if e.due_date < today)
    p.cases = list(Case.objects.filter(Q(property__in=ids) | Q(lease__in=leases)).exclude(status=Case.Status.CLOSED)
                   .select_related("case_type", "property", "owner").distinct().order_by("target_date", "pk"))
    p.requests, p.reports = asked(portfolio, user)
    if access.can_use(user, "maintenance"):
        from apps.maintenance.models import Job

        p.jobs = list(Job.objects.filter(property__in=ids, status__in=Job.OPEN).select_related("property", "owner")
                      .order_by("target_date", "pk"))
    if access.can_use(user, "compliance"):
        from apps.compliance import workflow

        rows = workflow.statuses(workflow.requirements(property__in=ids), today)
        p.certificates = workflow.summary(today, rows=[(r.pk, s) for r, s in rows])
        p.problems = [(r, s) for r, s in rows if s[1] != "Valid"]
    if access.can_use(user, "energy"):
        from apps.energy import carbon
        from apps.energy.models import EnergySettings, Meter

        settings = EnergySettings.load()
        meters = [m for m in Meter.objects.filter(property__in=ids).select_related("fuel", "property")
                  if carbon.counted(m, settings)]
        year = carbon.summarise(meters, carbon.last_complete_year(today), None, settings) if meters else None
        p.energy = year if year and year.fuels else None
    p.projects = list(rules.visible(user).filter(property_links__property__in=ids, status__in=("active", "paused"))
                      .select_related("project_type", "lead").distinct())

    # Who is doing the work. A part with no surveyor of its own is with the surveyor for what it is part of.
    counts = {}

    def add(person_id, what):
        worker = counts.setdefault(person_id, Worker(None))
        setattr(worker, what, getattr(worker, what) + 1)

    for pk in ids:
        add(whose[pk], "properties")
    for case in p.cases:
        add(case.owner_id, "cases")
    for job in p.jobs or []:
        add(job.owner_id, "jobs")
    for event in p.dates:
        if event.due_date < today:
            manager = next((whose[x.pk] for x in event.lease.properties.all() if whose.get(x.pk)), None)
            add(event.assigned_to_id or manager, "overdue")
    people = {u.pk: u for u in get_user_model().objects.filter(pk__in=[k for k in counts if k])}
    for pk, worker in counts.items():
        worker.person = people.get(pk)
    p.workers = sorted(counts.values(), key=lambda w: (w.person is None, -w.properties,
                                                       (w.person.get_full_name() or w.person.username) if w.person else ""))
    return p


def waiting(user):
    """For My work: each portfolio this person looks after, with how many requests and reports its departments have in."""
    rows = []
    for portfolio in led_by([user.pk]).select_related("manager"):
        cases, reports = asked(portfolio, user)
        rows.append({"portfolio": portfolio, "requests": len(cases), "reports": len(reports),
                     "deputy": portfolio.manager_id != user.pk})
    return rows
