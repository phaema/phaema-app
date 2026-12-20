# SPDX-License-Identifier: AGPL-3.0-or-later
"""Energy use and emissions for a building or the estate in a financial year.

Each period of use is shared between financial years (April to March) by days. Quantities become kWh with the
fuel's kWh per unit, and emissions use the conversion factors for the calendar year the financial year starts in,
the year covering most of it (the Welsh public sector rule), or the latest earlier set. Electricity is reported at
the grid average (location-based). Sub-meters are shown but not counted again. Energy used is fuel and electricity
bought in, plus electricity generated on site less any exported; generation itself has no emissions here."""
from collections import defaultdict, namedtuple
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from apps.properties.models import Property

from . import factors as factor_sets
from .models import Consumption, EnergySettings, Fuel, Meter

ZERO = Decimal("0")
FuelYear = namedtuple("FuelYear", "fuel quantity kwh cost scope1 scope2 scope3 estimated days")
Year = namedtuple("Year", "start label fuels kwh water cost scope1 scope2 scope3 total area intensity carbon_m2 "
                          "estimated complete factor_set")


def year_bounds(start):
    return date(start, 4, 1), date(start + 1, 3, 31)


def year_label(start):
    return f"{start}-{str(start + 1)[-2:]}"


def current_year(on=None):
    on = on or date.today()
    return on.year if on.month >= 4 else on.year - 1


def last_complete_year(on=None):
    return current_year(on) - 1


def _overlap(c, start, end):
    lo, hi = max(c.period_from, start), min(c.period_to, end)
    return (hi - lo).days + 1 if hi >= lo else 0


def counted(meter, settings=None):
    """Whether a meter counts in the council's totals."""
    settings = settings or EnergySettings.load()
    if meter.kind == Meter.Kind.SUB:
        return False
    return meter.paid_by != Meter.Payer.TENANT or settings.include_tenant_paid


def floor_area(prop):
    value = prop.floor_area("gross")[0] or prop.floor_area("net")[0]
    return Decimal(value) if value else None


def _q(value, places="0.01"):
    return value.quantize(Decimal(places), ROUND_HALF_UP)


def summarise(meters, start, area=None, settings=None):
    """The financial year starting in `start` for these meters (already chosen as counted or not)."""
    begin, end = year_bounds(start)
    factor_set, table = factor_sets.for_year(start)
    by_fuel = defaultdict(lambda: {"quantity": ZERO, "cost": ZERO, "estimated": False, "days": set()})
    meters = list(meters)
    uses = Consumption.objects.filter(meter__in=meters, period_to__gte=begin, period_from__lte=end) \
        .select_related("meter__fuel")
    for c in uses:
        days = _overlap(c, begin, end)
        if not days:
            continue
        share = Decimal(days) / Decimal(c.days)
        row = by_fuel[c.meter.fuel]
        row["quantity"] += c.quantity * share
        row["cost"] += (c.cost or ZERO) * share
        row["estimated"] = row["estimated"] or c.estimated
        lo = max(c.period_from, begin)
        row["days"].update((lo + timedelta(days=n)).toordinal() for n in range(days))
    year_days = (end - begin).days + 1
    fuels, kwh, water, cost = [], ZERO, ZERO, ZERO
    s1 = s2 = s3 = ZERO
    for fuel in sorted(by_fuel, key=lambda f: (f.order, f.name)):
        row = by_fuel[fuel]
        quantity = row["quantity"]
        amount = quantity if fuel.kind == Fuel.Kind.WATER else quantity * fuel.kwh_per_unit
        e1 = e2 = e3 = ZERO
        factor = table.get(fuel.pk)
        if factor is not None and fuel.kind not in (Fuel.Kind.GENERATION, Fuel.Kind.EXPORT):
            direct = amount * factor.direct
            if fuel.scope == "1":
                e1 = direct
            elif fuel.scope == "2":
                e2 = direct
            else:
                e3 += direct
            e3 += amount * (factor.transmission + factor.well_to_tank)
        if fuel.kind == Fuel.Kind.WATER:
            water += amount
        elif fuel.kind == Fuel.Kind.EXPORT:
            kwh -= amount
        else:
            kwh += amount
        cost += row["cost"]
        s1, s2, s3 = s1 + e1, s2 + e2, s3 + e3
        fuels.append(FuelYear(fuel, _q(quantity), _q(amount), _q(row["cost"]), _q(e1 / 1000, "0.001"),
                              _q(e2 / 1000, "0.001"), _q(e3 / 1000, "0.001"), row["estimated"],
                              len(row["days"])))
    total = (s1 + s2 + s3) / 1000
    intensity = _q(kwh / area, "0.1") if area and kwh else None
    carbon_m2 = _q((s1 + s2) / area, "0.1") if area and (s1 + s2) else None
    complete = all(f.days >= year_days for f in fuels) if fuels else False
    return Year(start, year_label(start), fuels, _q(kwh), _q(water), _q(cost), _q(s1 / 1000, "0.001"),
                _q(s2 / 1000, "0.001"), _q(s3 / 1000, "0.001"), _q(total, "0.001"), area, intensity, carbon_m2,
                any(f.estimated for f in fuels), complete, factor_set)


def meters_for(prop):
    """The meters on a property and everything that is part of it."""
    ids = {prop.pk, *prop._descendant_ids()}
    return Meter.objects.filter(property_id__in=ids).select_related("fuel", "property")


def property_years(prop, years, settings=None):
    settings = settings or EnergySettings.load()
    meters = [m for m in meters_for(prop) if counted(m, settings)]
    area = floor_area(prop)
    return [summarise(meters, y, area, settings) for y in years]


def estate(start, settings=None):
    """The council's totals for the year, the tenant-paid group, and each building with meters."""
    settings = settings or EnergySettings.load()
    meters = list(Meter.objects.select_related("fuel", "property"))
    council = [m for m in meters if counted(m, settings)]
    tenant = [m for m in meters if m.kind == Meter.Kind.MAIN and m.paid_by == Meter.Payer.TENANT
              and not settings.include_tenant_paid]
    buildings = []
    for pid in sorted({m.property_id for m in council}):
        prop = next(m.property for m in council if m.property_id == pid)
        year = summarise([m for m in council if m.property_id == pid], start, floor_area(prop), settings)
        if year.fuels:
            buildings.append((prop, year))
    return {
        "council": summarise(council, start, None, settings),
        "tenant": summarise(tenant, start, None, settings) if tenant else None,
        "buildings": buildings,
        "area": sum((y.area for _p, y in buildings if y.area), ZERO) or None,
    }


def people(prop, start):
    """People based in the property at the end of the financial year: each occupier's latest headcount on or before
    31 March, in the property and its parts. None when no headcount is recorded."""
    from apps.space.models import Headcount

    _begin, end = year_bounds(start)
    ids = {prop.pk, *prop._descendant_ids()}
    latest = {}
    for h in Headcount.objects.filter(building_id__in=ids, counted_on__lte=end).order_by("counted_on"):
        latest[(h.building_id, h.occupier_id)] = h.people
    return sum(latest.values()) if latest else None


def per_person(year, count):
    return _q(year.kwh / count, "1") if count and year.kwh else None


def gaps(on=None, days=90):
    """Meters in use with nothing recorded in the last `days` days."""
    on = on or date.today()
    since = on - timedelta(days=days)
    recent = set(Consumption.objects.filter(period_to__gte=since).values_list("meter_id", flat=True))
    return [m for m in Meter.objects.select_related("fuel", "property").order_by("property__reference")
            if m.in_use(on) and m.pk not in recent and (m.installed_on is None or m.installed_on <= since)]


def buildings_without_meters():
    """Buildings in use with no meter recorded."""
    have = set(Meter.objects.values_list("property_id", flat=True))
    return list(Property.objects.filter(property_type=Property.PropertyType.BUILDING, disposed_on__isnull=True)
                .exclude(occupation=Property.Occupation.VACANT).exclude(pk__in=have).defer("boundary")
                .order_by("reference"))
