# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reinstatement costs for buildings insurance: the current figure for each building or unit, brought up to date
with an index between full assessments, the schedule for the council's insurer, and each recharged lease's share."""
from collections import namedtuple
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from apps.properties.models import Property

from .models import IndexPoint, ReinstatementCost, ValuationSettings

Indexed = namedtuple("Indexed", "value factor note", defaults=(None, None, ""))
SumInsured = namedtuple("SumInsured", "property value source assessment share")
DUE_WITHIN_DAYS = 90
INSURED_TYPES = (Property.PropertyType.BUILDING, Property.PropertyType.UNIT)


def current(prop):
    return prop.reinstatement_costs.select_related("valuer").first()


def index_name(assessment, settings=None):
    return assessment.index.strip() or (settings or ValuationSettings.load()).reinstatement_index.strip()


def indexed(assessment, on=None, settings=None):
    """The assessed cost brought forward to `on` with the index. The assessed figure is used as it is when the
    index values are missing, with a note saying so."""
    on = on or date.today()
    if assessment is None:
        return Indexed()
    if assessment.assessed_on >= on:
        return Indexed(assessment.amount, Decimal("1"), "")
    name = index_name(assessment, settings)
    if not name:
        return Indexed(assessment.amount, None, "No index set: the assessed figure is used")
    start, end = IndexPoint.at(name, assessment.assessed_on), IndexPoint.at(name, on)
    if start is None or end is None or not start.value:
        return Indexed(assessment.amount, None, f"{name}: index values missing, the assessed figure is used")
    factor = (end.value / start.value).quantize(Decimal("0.0001"), ROUND_HALF_UP)
    return Indexed((assessment.amount * factor).quantize(Decimal("1"), ROUND_HALF_UP), factor,
                   f"{name} {start.value} to {end.value}")


def _area(prop):
    return prop.gia_sqm if prop.gia_sqm else prop.nia_sqm


def sum_insured(prop, on=None, settings=None):
    """The property's own indexed figure, or, for a unit with none, its share of the building's figure by floor
    area (GIA, or NIA where GIA is not recorded), compared with the other units in the building."""
    own = current(prop)
    if own is not None:
        return SumInsured(prop, indexed(own, on, settings).value, "own", own, None)
    if prop.property_type != Property.PropertyType.UNIT or prop.parent_id is None:
        return SumInsured(prop, None, "none", None, None)
    building = prop.parent
    while building is not None and building.property_type != Property.PropertyType.BUILDING:
        building = building.parent
    if building is None:
        return SumInsured(prop, None, "none", None, None)
    figure = current(building)
    area = _area(prop)
    units = Property.objects.filter(pk__in=building._descendant_ids(), property_type=Property.PropertyType.UNIT)
    total = sum((_area(u) or Decimal("0") for u in units), Decimal("0"))
    if figure is None or not area or not total:
        return SumInsured(prop, None, "none", figure, None)
    share = (area / total).quantize(Decimal("0.0001"), ROUND_HALF_UP)
    value = (indexed(figure, on, settings).value * share).quantize(Decimal("1"), ROUND_HALF_UP)
    return SumInsured(prop, value, "share", figure, share)


def assessments(on=None):
    """The current assessment for every property that has one, with its indexed figure today."""
    settings = ValuationSettings.load()
    latest = {}
    for a in ReinstatementCost.objects.select_related("property", "valuer").order_by("property_id", "-assessed_on",
                                                                                     "-pk"):
        latest.setdefault(a.property_id, a)
    return [(a, indexed(a, on, settings)) for a in sorted(latest.values(), key=lambda a: a.property.reference)]


def missing():
    """Buildings with no figure, neither for the building nor for any unit in it."""
    have = set(ReinstatementCost.objects.values_list("property_id", flat=True))
    out = []
    for b in Property.objects.filter(property_type=Property.PropertyType.BUILDING, disposed_on__isnull=True) \
            .order_by("reference"):
        if b.pk in have or have.intersection(b._descendant_ids()):
            continue
        out.append(b)
    return out


def due(on=None, within=DUE_WITHIN_DAYS):
    """Current assessments whose next full assessment is due within `within` days, or overdue."""
    on = on or date.today()
    limit = on + timedelta(days=within)
    return [(a, i) for a, i in assessments(on) if a.next_full_assessment and a.next_full_assessment <= limit]


def recharged_leases(on=None):
    """Leases out on which the landlord insures and recharges, with the sum insured for the premises and its share of
    the building's figure: the basis for sharing out the premium."""
    from apps.leases.models import Lease

    settings = ValuationSettings.load()
    rows = []
    leases = Lease.objects.filter(direction=Lease.Direction.OUT, status__in=("current", "holding_over"),
                                  insurance=Lease.Insurance.LANDLORD_RECHARGED) \
        .select_related("counterparty").prefetch_related("properties").order_by("reference")
    for lease in leases:
        parts = [sum_insured(p, on, settings) for p in lease.properties.all()]
        value = sum((p.value for p in parts if p.value is not None), Decimal("0")) if parts else None
        complete = bool(parts) and all(p.value is not None for p in parts)
        buildings = {}
        for p in parts:
            if p.source == "share" and p.assessment is not None:
                buildings[p.assessment.property_id] = p.assessment
        building_value = sum((indexed(a, on, settings).value for a in buildings.values()), Decimal("0")) \
            if buildings else None
        share = (value / building_value * 100).quantize(Decimal("0.01"), ROUND_HALF_UP) \
            if building_value and value is not None else None
        rows.append((lease, parts, value if complete else None, building_value, share, complete))
    return rows
