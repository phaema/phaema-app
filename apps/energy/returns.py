# SPDX-License-Identifier: AGPL-3.0-or-later
"""The figures councils send each year: a buildings return laid out like the Welsh public sector net zero reporting
template, and the activity data the LGA and Local Partnerships greenhouse gas accounting tool asks for.

Both are starting points for the council's climate officer, who completes and sends the return. The Welsh template
works out emissions itself, so its export gives activity data (kWh, m³), each site's ownership category, occupied
floor area and data tier. Sites over 500 m² are listed one by one; smaller ones are added together for each
category, as the guide allows. Let buildings follow the guide: those let to another public body or to deliver
public services are included where the council pays the bills; those let to a business for its own use, or where
the tenant pays, are left out and listed for the officer to confirm."""
from collections import defaultdict, namedtuple
from decimal import Decimal

from apps.properties.models import Property

from . import carbon
from .models import Consumption, EnergySettings, Fuel, Meter

ZERO = Decimal("0")
SMALL_SITE_M2 = Decimal("500")
WATER_TREATED = Decimal("0.95")  # the guide's assumption unless treatment is metered

OWN = "Buildings we own and occupy"
LEASED_IN = "Buildings we lease in from other organisations"
LET_SERVICES = "Buildings we lease out to deliver services"
LET_PUBLIC = "Buildings we lease out to another public body"
CATEGORIES = [OWN, LEASED_IN, LET_SERVICES, LET_PUBLIC]

Site = namedtuple("Site", "prop category year tiers sites notes")
Left = namedtuple("Left", "prop reason")
Generation = namedtuple("Generation", "prop fuel generated exported")


def _current_lets(prop):
    from apps.leases.models import Lease

    ids = {prop.pk, *prop._descendant_ids()}
    return list(Lease.objects.filter(direction=Lease.Direction.OUT, status__in=("current", "holding_over"),
                                     properties__id__in=ids).select_related("counterparty").distinct())


def category(prop):
    """The Welsh ownership category for a site, or (None, reason) when the guide leaves it out."""
    if prop.occupation == Property.Occupation.LET:
        tenants = [lease.counterparty for lease in _current_lets(prop) if lease.counterparty_id]
        kinds = {t.party_type for t in tenants}
        if "public" in kinds:
            return LET_PUBLIC, ""
        if "charity" in kinds:
            return LET_SERVICES, ""
        names = ", ".join(sorted({t.name for t in tenants})) or "a tenant"
        return None, f"Let to {names} for its own use: the guide leaves these out. Include it by hand if the " \
                     "tenant delivers public services for the council."
    if prop.tenure == Property.Tenure.LEASEHOLD:
        return LEASED_IN, ""
    return OWN, ""


def tier(sources, estimated):
    """The data tier as the Welsh guide defines it: 3 for metered or billed kWh, lower for estimates."""
    if not sources:
        return ""
    if sources <= {Consumption.Source.ESTIMATE}:
        return "1 or 2 (estimated: say how)"
    if Consumption.Source.ESTIMATE in sources:
        return "3, with estimated periods"
    return "3 (estimated reads)" if estimated else "3"


def _sources(meters, start):
    begin, end = carbon.year_bounds(start)
    out = defaultdict(lambda: [set(), False])
    for c in Consumption.objects.filter(meter__in=meters, period_to__gte=begin, period_from__lte=end) \
            .select_related("meter__fuel"):
        row = out[c.meter.fuel_id]
        row[0].add(c.source)
        row[1] = row[1] or c.estimated
    names = dict(Fuel.objects.filter(pk__in=out).values_list("pk", "name"))
    return {names[fuel_id]: tier(s, e) for fuel_id, (s, e) in out.items()}


def tier_text(tiers):
    """"Grid electricity: 3; Natural gas: 3 (estimated reads)", or one tier when every fuel has the same."""
    values = set(tiers.values())
    if len(values) == 1:
        return values.pop()
    return "; ".join(f"{name}: {t}" for name, t in sorted(tiers.items()))


def welsh(start, keep=None):
    """Sites, the generation table, and the buildings left out, for the financial year starting in `start`.
    `keep(prop)` limits it to the buildings a filter allows."""
    settings = EnergySettings.load()
    meters = [m for m in Meter.objects.select_related("fuel", "property")
              if m.kind == Meter.Kind.MAIN and m.paid_by != Meter.Payer.TENANT]
    by_prop = defaultdict(list)
    for m in meters:
        by_prop[m.property_id].append(m)
    sites, left, generation = [], [], []
    for pid in sorted(by_prop, key=lambda p: by_prop[p][0].property.reference):
        prop = by_prop[pid][0].property
        if keep and not keep(prop):
            continue
        chosen = by_prop[pid]
        year = carbon.summarise(chosen, start, carbon.floor_area(prop), settings)
        if not year.fuels:
            continue
        cat, reason = category(prop)
        if cat is None:
            left.append(Left(prop, reason))
            continue
        notes = []
        if not year.complete:
            notes.append("Not every fuel has figures for the whole year.")
        if not year.area:
            notes.append("Floor area not recorded.")
        if any(m.paid_by == Meter.Payer.RECHARGED for m in chosen):
            notes.append("Some energy is recharged to a tenant.")
        sites.append(Site(prop, cat, year, _sources(chosen, start), 1, " ".join(notes)))
        made = [f for f in year.fuels if f.fuel.kind == Fuel.Kind.GENERATION]
        sent = sum((f.kwh for f in year.fuels if f.fuel.kind == Fuel.Kind.EXPORT), ZERO)
        if made or sent:
            generation.append(Generation(prop, ", ".join(f.fuel.name for f in made),
                                         sum((f.kwh for f in made), ZERO), sent))
    listed = {x.prop.pk for x in left}
    for m in Meter.objects.filter(kind=Meter.Kind.MAIN, paid_by=Meter.Payer.TENANT).select_related("property") \
            .order_by("property__reference"):
        if m.property_id in listed or (keep and not keep(m.property)):
            continue
        listed.add(m.property_id)
        left.append(Left(m.property, "The tenant pays for its energy: report it as downstream leased assets only "
                                     "if the council chooses to."))
    return sites, generation, left


def fuel_columns(sites):
    """The fuels in use, in their order: water and generation are given their own columns."""
    ids = {f.fuel.pk for s in sites for f in s.year.fuels}
    return list(Fuel.objects.filter(pk__in=ids).exclude(kind__in=(Fuel.Kind.WATER, Fuel.Kind.GENERATION,
                                                                  Fuel.Kind.EXPORT)))


def welsh_rows(sites):
    """One row a site over 500 m² (or with no floor area), and one row for each category's smaller sites added
    together."""
    fuels = fuel_columns(sites)
    big, small = [], defaultdict(list)
    for s in sites:
        if s.year.area and s.year.area <= SMALL_SITE_M2:
            small[s.category].append(s)
        else:
            big.append(s)

    def amounts(group):
        by_fuel, water, gen, export = defaultdict(lambda: ZERO), ZERO, ZERO, ZERO
        for s in group:
            for f in s.year.fuels:
                kind = f.fuel.kind
                if kind == Fuel.Kind.WATER:
                    water += f.kwh
                elif kind == Fuel.Kind.GENERATION:
                    gen += f.kwh
                elif kind == Fuel.Kind.EXPORT:
                    export += f.kwh
                else:
                    by_fuel[f.fuel.pk] += f.kwh
        return [by_fuel.get(f.pk) for f in fuels], water, gen, export

    rows = []
    for s in sorted(big, key=lambda s: (CATEGORIES.index(s.category), s.prop.reference)):
        values, water, gen, export = amounts([s])
        tiers = tier_text(s.tiers)
        rows.append([s.category, s.prop.reference, s.prop.name, s.prop.use_text(with_class=False), s.prop.postcode,
                     s.prop.uprn, s.year.area, 1, *values, water or None,
                     (water * WATER_TREATED).quantize(Decimal("0.01")) if water else None, gen or None,
                     export or None, tiers, "Yes" if s.year.complete else "No", s.notes])
    for cat in CATEGORIES:
        group = small.get(cat)
        if not group:
            continue
        values, water, gen, export = amounts(group)
        merged = {}
        for s in group:
            for name, t in s.tiers.items():
                merged[name] = t if merged.get(name, t) == t else "mixed: see each site"
        tiers = tier_text(merged)
        refs = ", ".join(s.prop.reference for s in group)
        rows.append([cat, "", f"Sites of 500 m² or less ({len(group)})", "", "", "",
                     sum((s.year.area for s in group), ZERO), len(group), *values, water or None,
                     (water * WATER_TREATED).quantize(Decimal("0.01")) if water else None, gen or None,
                     export or None, tiers, "Yes" if all(s.year.complete for s in group) else "No", refs])
    return fuels, rows


Activity = namedtuple("Activity", "group fuel scope unit quantity kwh scope1 scope2 scope3")


def lga(start, keep=None):
    """Activity data by fuel for the council's buildings, and separately for let buildings where the tenant pays."""
    settings = EnergySettings.load()
    meters = list(Meter.objects.select_related("fuel", "property"))
    if keep:
        meters = [m for m in meters if keep(m.property)]
    groups = [("Council buildings", [m for m in meters if carbon.counted(m, settings)])]
    if not settings.include_tenant_paid:
        groups.append(("Downstream leased assets", [m for m in meters if m.kind == Meter.Kind.MAIN
                                                    and m.paid_by == Meter.Payer.TENANT]))
    out = []
    for name, chosen in groups:
        year = carbon.summarise(chosen, start, None, settings)
        for f in year.fuels:
            unit = "m³" if f.fuel.kind == Fuel.Kind.WATER else f.fuel.unit
            out.append(Activity(name, f.fuel, f.fuel.scope, unit, f.quantity,
                                None if f.fuel.kind == Fuel.Kind.WATER else f.kwh, f.scope1, f.scope2, f.scope3))
    return out


def welsh_workbook(start, sites, generation, left):
    """The Welsh return as an Excel workbook with a sheet for each part of the template's buildings section."""
    import io

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    fuels, rows = welsh_rows(sites)
    n_fuels = len(fuels)
    wb = Workbook()

    def sheet(title, header, data, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = title
        ws.append(header)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1D3557")
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        for row in data:
            ws.append([float(v) if isinstance(v, Decimal) else v for v in row])
        for i, label in enumerate(header, start=1):
            width = max([len(str(label))] + [len(str(r[i - 1])) for r in data if r[i - 1] is not None])
            ws.column_dimensions[ws.cell(1, i).column_letter].width = min(width + 2, 60)
        ws.freeze_panes = "A2"
        return ws

    label = carbon.year_label(start)
    notes = [
        [f"Buildings part of the Welsh public sector net zero return, {label}, from PHAEMA."],
        ["A starting point for the council's climate officer to check and copy into the Welsh Government template; "
         "the template works out the emissions."],
        ["Sites over 500 m² have a row each; smaller sites are added together for each ownership category."],
        ["Ownership category comes from each property in PHAEMA: change it where the council knows better."],
        ["Occupied floor area is the property's gross internal area (or net where no gross is recorded) at 31 March: "
         "reduce it for parts let to others or shared."],
        ["Water treatment is 95% of supply, as the guide assumes unless treatment is metered."],
        ["Data tier: 3 for metered or billed kWh, '1 or 2' where figures were entered as estimates (say how they "
         "were made)."],
        ["Grid electricity is at the grid average (location-based); green tariffs are not counted as zero."],
    ]
    sheet("Notes", ["About this workbook"], notes, first=True)
    sheet("Site information", ["Ownership category", "Asset reference", "Site", "Building type", "Postcode", "UPRN",
                               "Occupied floor area m²", "Sites"], [r[:8] for r in rows])
    sheet("Buildings", ["Ownership category", "Asset reference", "Site", *[f"{f.name} (kWh)" for f in fuels],
                        "Data tier", "Whole year", "Notes"],
          [[r[0], r[1], r[2], *r[8:8 + n_fuels], *r[-3:]] for r in rows])
    sheet("Water", ["Ownership category", "Asset reference", "Site", "Water supply m³",
                    "Water treatment m³ (95% of supply)"],
          [[r[0], r[1], r[2], r[8 + n_fuels], r[9 + n_fuels]] for r in rows if r[8 + n_fuels]])
    sheet("Renewables", ["Asset reference", "Site", "Technology", "Generated kWh", "Exported kWh",
                         "Used on site kWh", "Availability % (add by hand)"],
          [[g.prop.reference, g.prop.name, g.fuel, g.generated, g.exported, g.generated - g.exported, None]
           for g in generation])
    sheet("Left out", ["Asset reference", "Site", "Why"], [[x.prop.reference, x.prop.name, x.reason] for x in left])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
