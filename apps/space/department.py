# SPDX-License-Identifier: AGPL-3.0-or-later
"""The later stages of the departments' pages (claude/design-occupier-liaison.md, stages 3, 6, 7 and 8).

- Building safety at a glance: compliance status and open remedial actions, read only. Compliance stays with
  estates and maintenance; this only shows where things stand.
- Occupancy counts and public use figures recorded by a department's property liaison.
- The yearly confirmation, asked from the start of each financial year (April): "is this still right?"
- Costs to the department, behind a council switch (Module settings, off by default): showing, never charging.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Avg, Max
from django.utils import timezone

from apps.core.models import ModuleSettings

from . import costs, liaison, summary
from .models import ZERO, OccupancyCount, Occupier, UseFigure, YearlyConfirmation, financial_year_label

SURVEY_DAYS = 28  # occupancy counts summarised over the last four weeks


# ---------------------------------------------------------------- building safety at a glance

@dataclass
class Safety:
    rows: list = field(default_factory=list)  # (requirement, colour, label)
    actions: list = field(default_factory=list)  # open remedial actions, oldest due first
    overdue: int = 0

    @property
    def red(self):
        return sum(1 for _r, colour, _l in self.rows if colour == "red")


def safety(building, today=None):
    """Compliance status for the building and its parts, or None when the compliance module is off."""
    if not ModuleSettings.load().compliance_enabled:
        return None
    from apps.compliance import workflow
    from apps.compliance.models import Action
    from apps.properties.models import Property

    today = today or date.today()
    parts = Property.objects.filter(pk__in=[building.pk, *building._descendant_ids()])
    rows = [(req, status[0], status[1]) for req, status in workflow.statuses(workflow.requirements(property__in=parts),
                                                                               today)]
    actions = list(Action.objects.filter(certificate__requirement__property__in=parts,
                                         certificate__requirement__active=True, done_on__isnull=True)
                   .select_related("certificate__requirement__kind").order_by("due_on"))
    overdue = sum(1 for a in actions if a.due_on and a.due_on < today)
    return Safety(rows, actions, overdue)


# ---------------------------------------------------------------- occupancy counts

@dataclass
class CountSummary:
    label: str
    counts: int
    average: Decimal | None
    peak: int
    places: int | None

    def percent(self, value):
        if self.places and value is not None:
            return (Decimal(value) / Decimal(self.places) * 100).quantize(Decimal("1"))
        return None

    @property
    def average_percent(self):
        return self.percent(self.average)

    @property
    def peak_percent(self):
        return self.percent(self.peak)


def count_summaries(building, occupier_ids=None, days=SURVEY_DAYS):
    """Average and peak people present over the last few weeks, for each space (or occupier's whole share)."""
    since = timezone.now() - timedelta(days=days)
    qs = OccupancyCount.objects.filter(building=building, counted_at__gte=since)
    if occupier_ids is not None:
        qs = qs.filter(occupier_id__in=occupier_ids)
    found = []
    groups = qs.values("space", "occupier").annotate(average=Avg("present"), peak=Max("present"),
                                                     places=Max("places"))
    from .models import Space

    spaces = {s.pk: s for s in Space.objects.filter(building=building)}
    occupiers = {o.pk: o for o in Occupier.objects.filter(pk__in={g["occupier"] for g in groups if g["occupier"]})}
    for g in groups:
        space = spaces.get(g["space"])
        who = occupiers.get(g["occupier"])
        label = str(space) if space else (f"{who.name}: all of its space" if who else "Whole building")
        n = qs.filter(space=g["space"], occupier=g["occupier"]).count()
        found.append(CountSummary(label, n, Decimal(str(g["average"])).quantize(Decimal("0.1")), g["peak"],
                                  g["places"]))
    return sorted(found, key=lambda c: c.label)


def places_for(building, occupier, space=None):
    """The places in what is being counted: the space's capacity, or the occupier's capacity in the building."""
    if space is not None:
        return space.capacity
    for h in summary.holdings(building):
        if h.occupier.pk == occupier.pk:
            return int(h.capacity) if h.capacity else None
    return None


def spaces_held(building, occupier_ids):
    """Spaces in the building that these occupiers hold today (for the count form)."""
    seen = {}
    for o in summary.current_occupations(building):
        if o.occupier_id in occupier_ids and o.space_id and o.space.building_id == building.pk:
            seen[o.space_id] = o.space
    return sorted(seen.values(), key=lambda s: (-s.level, str(s)))


# ---------------------------------------------------------------- public use figures from departments

def use_to_check(user):
    """Public use figures entered by departments, not yet checked, for buildings this surveyor manages."""
    return (UseFigure.objects.filter(from_department=True, checked_on__isnull=True, building__managing_surveyor=user)
            .select_related("building", "measure"))


# ---------------------------------------------------------------- yearly confirmation

def current_year(today=None):
    return costs.year_of(today or date.today())


def pairs(occupiers=None, today=None):
    """(occupier, building) for every active occupier with a property liaison, and every building where it or an
    occupier below it is in occupation today. These are what each yearly confirmation covers."""
    today = today or date.today()
    qs = Occupier.objects.filter(active=True, liaison__isnull=False, liaison__is_active=True)
    if occupiers is not None:
        qs = qs.filter(pk__in=[o.pk for o in occupiers])
    from .models import Occupation

    found = []
    for occupier in qs.select_related("liaison").order_by("name"):
        family = {o.pk for o in occupier.family()}
        buildings = {o.building for o in Occupation.objects.filter(occupier_id__in=family).select_related("building")
                     if o.current(today)}
        for b in sorted(buildings, key=lambda b: b.reference):
            found.append((occupier, b))
    return found


@dataclass
class ConfirmationRow:
    occupier: object
    building: object
    confirmation: object = None

    @property
    def status(self):
        if self.confirmation is None:
            return "outstanding"
        return "action" if self.confirmation.needs_action else "done"


def confirmation_rows(year=None, occupiers=None, today=None):
    year = current_year(today) if year is None else year
    answers = {(c.occupier_id, c.building_id): c
               for c in YearlyConfirmation.objects.filter(year_starting=year).select_related("confirmed_by")}
    return [ConfirmationRow(o, b, answers.get((o.pk, b.pk))) for o, b in pairs(occupiers, today)]


def due_for(user, today=None):
    """Confirmations this property liaison still has to give this year, as (occupier, building)."""
    mine = Occupier.objects.filter(liaison=user, active=True)
    return [(r.occupier, r.building) for r in confirmation_rows(occupiers=mine, today=today)
            if r.confirmation is None]


def changes_to_deal_with(user):
    """Changes departments reported in a yearly confirmation, for buildings this surveyor manages."""
    return (YearlyConfirmation.objects.filter(answer=YearlyConfirmation.Answer.CHANGES, dealt_with_on__isnull=True,
                                              building__managing_surveyor=user)
            .select_related("occupier", "building"))


def send_reminders(base_url, today=None):
    """Once each financial year, from 1 April: email each property liaison with confirmations still to give.
    Called by the daily housekeeping; returns the number of emails sent."""
    from django.urls import reverse

    from apps.core import staff_email
    from apps.core.models import Heartbeat

    if not ModuleSettings.load().space_enabled:
        return 0
    year = current_year(today)
    name = f"confirmation-reminder-{year}"
    if Heartbeat.last(name):
        return 0
    waiting = {}
    for row in confirmation_rows(year=year, today=today):
        if row.confirmation is None and row.occupier.liaison.email:
            waiting.setdefault(row.occupier.liaison, []).append(row)
    sent, missed = 0, False
    for person, rows in waiting.items():
        told = f"{name}-{person.pk}"
        if Heartbeat.last(told):
            continue
        if staff_email.waiting(person.email):
            missed = True
            continue
        lines = [f"Hello {person.get_full_name() or person.get_username()},", "",
                 f"It is the start of the {financial_year_label(year)} financial year. Please check that PHAEMA "
                 "still has the right details for your department's buildings, and confirm them or tell the estates "
                 "team what has changed:", ""]
        lines += [f"- {r.building.name} ({r.occupier.name})" for r in rows]
        lines += ["", f"Open your buildings: {base_url.rstrip('/')}{reverse('occupier:home')}"]
        try:
            went = staff_email.send(f"Please confirm your buildings for {financial_year_label(year)}",
                                    "\n".join(lines), person.email)
        except staff_email.MailServerDown:
            missed = True
            break  # try the rest in the next run
        if went:
            Heartbeat.beat(told)
            sent += 1
        else:
            missed = True
    if not missed:
        Heartbeat.beat(name, "everyone told")
        Heartbeat.objects.filter(name__startswith=f"{name}-").delete()
    return sent


# ---------------------------------------------------------------- costs to the department

def costs_visible():
    m = ModuleSettings.load()
    return bool(m.space_enabled and m.space_costing_enabled and m.department_costs_visible)


@dataclass
class DepartmentCost:
    share: object

    @property
    def cash_per_sqm(self):
        return (self.share.cash / self.share.area).quantize(Decimal("0.01")) if self.share.area else None

    @property
    def cash_per_person(self):
        return (self.share.cash / self.share.people).quantize(Decimal("1")) if self.share.people else None


def costs_for(user, building, year):
    """This contact's occupiers' shares of the building's costs for the year, or None when not shown."""
    if not costs_visible():
        return None
    mine = {o.pk for o in liaison.occupiers_for(user)}
    sharing = costs.share_out(building, year)
    shares = [DepartmentCost(s) for s in sharing.shares if s.occupier is not None and s.occupier.pk in mine]
    return {"sharing": sharing, "shares": shares, "year": year, "label": financial_year_label(year),
            "has_costs": sharing.total > ZERO}


def cost_year(building, today=None):
    """The year to show: the last complete financial year if it has costs (the current year's figures are usually
    part-year estimates), else the latest year with costs, else the last complete year."""
    today = today or date.today()
    last_complete = costs.year_of(today) - 1
    years = [y for y in costs.years_held(building) if costs.building_costs(building, y)]
    if last_complete in years:
        return last_complete
    return years[0] if years else last_complete
