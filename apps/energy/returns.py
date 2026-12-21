# SPDX-License-Identifier: AGPL-3.0-or-later
"""Figures for the council's annual emissions returns.

- Wales: a workbook laid out like the tabs of the Welsh Government's net zero reporting template (site information,
  grid electricity, heat and fuels, water, renewables), one row for each property with meters, for an officer to
  check and copy into the template. The template applies its own conversion factors, so only quantities go in.
- England: a summary of the year by scope and fuel, for entering into the LGA and Local Partnerships greenhouse gas
  accounting tool.

Neither is the return itself: each says what an officer must still check or choose."""
import io
from collections import namedtuple

from apps.properties.models import Property

from . import carbon
from .models import EnergySettings, Fuel, Meter

Site = namedtuple("Site", "property year group category")

WELSH_SMALL_SQM = 500


def _category(prop, group):
    if group == "tenant":
        return "Leased out (choose: to deliver services, or to another public body)"
    if prop.tenure == Property.Tenure.LEASEHOLD:
        return "Leased in"
    return "Owned and occupied"


def sites(start, settings=None):
    """Each property with meters, with its figures for the year: the council's and, separately, tenant-paid."""
    settings = settings or EnergySettings.load()
    meters = list(Meter.objects.select_related("fuel", "property", "property__use_type"))
    groups = [("council", [m for m in meters if carbon.counted(m, settings)]),
              ("tenant", [m for m in meters if m.kind == Meter.Kind.MAIN and m.paid_by == Meter.Payer.TENANT
                          and not settings.include_tenant_paid])]
    out = []
    for group, chosen in groups:
        for pid in sorted({m.property_id for m in chosen}):
            prop = next(m.property for m in chosen if m.property_id == pid)
            year = carbon.summarise([m for m in chosen if m.property_id == pid], start, carbon.floor_area(prop),
                                    settings)
            if year.fuels:
                out.append(Site(prop, year, group, _category(prop, group)))
    return out


def welsh_workbook(start, settings=None):
    """The workbook's bytes."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    rows = sites(start, settings)
    label = carbon.year_label(start)
    wb = Workbook()
    about = wb.active
    about.title = "About"
    for line in [
        f"PHAEMA figures for the Welsh public sector net zero return, financial year {label}.",
        "Laid out like the tabs of the Welsh Government's net zero reporting template. Check each row, then copy "
        "the figures into the template, which applies its own conversion factors.",
        "Floor area is the property's gross internal area (or IPMS 2) as recorded in PHAEMA. The template asks for "
        "occupied floor area: change it where they differ, and share shared sites.",
        f"Sites of {WELSH_SMALL_SQM} m² or less may be reported together: see the 'Under 500 m²' column.",
        "Ownership: PHAEMA suggests one from the tenure and who pays; for buildings let out, choose whether they are "
        "let to deliver services or to another public body. Buildings let to another public body that reports them "
        "itself are left out of the return.",
        "Data tier: 'Metered' where every figure came from bills, readings or supplier files; 'Estimated' where any "
        "were estimated. Say in the notes how the data was collected.",
        "Electricity is at the grid average (location-based); green tariffs are listed on the Renewables tab for "
        "information.",
    ]:
        about.append([line])
    about.column_dimensions["A"].width = 120

    def sheet(title, headings):
        ws = wb.create_sheet(title)
        ws.append(headings)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1D3557")
        for i, h in enumerate(headings, start=1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = max(14, len(h) + 2)
        return ws

    site_ws = sheet("Site information", ["Site reference", "Site name", "Building type", "Floor area m²",
                                         "Under 500 m²", "Ownership", "Postcode", "UPRN"])
    elec_ws = sheet("Grid electricity", ["Site reference", "Site name", "kWh", "Data tier", "Notes"])
    fuel_ws = sheet("Heat and fuels", ["Site reference", "Site name", "Fuel", "kWh", "Data tier", "Notes"])
    water_ws = sheet("Water", ["Site reference", "Site name", "Cubic metres", "Data tier", "Notes"])
    ren_ws = sheet("Renewables", ["Site reference", "Site name", "Kind", "kWh", "Notes"])
    green = {m.property_id for m in Meter.objects.filter(green_tariff=True)}
    for s in rows:
        p, y = s.property, s.year
        area = y.area
        site_ws.append([p.reference, p.name, p.use_type.name if p.use_type else p.use_description, float(area) if area else None,
                        "Yes" if area and area <= WELSH_SMALL_SQM else ("" if area else "Floor area not recorded"),
                        s.category, p.postcode, p.uprn])
        note = "Part year" if not y.complete else ""
        for f in y.fuels:
            tier = "Estimated" if f.estimated else "Metered"
            if f.fuel.kind == Fuel.Kind.ELECTRICITY:
                elec_ws.append([p.reference, p.name, float(f.kwh), tier, note])
            elif f.fuel.kind in (Fuel.Kind.FUEL, Fuel.Kind.HEAT):
                fuel_ws.append([p.reference, p.name, f.fuel.name, float(f.kwh), tier, note])
            elif f.fuel.kind == Fuel.Kind.WATER:
                water_ws.append([p.reference, p.name, float(f.kwh), tier, note])
            else:
                ren_ws.append([p.reference, p.name, f.fuel.name, float(f.kwh), note])
        if p.pk in green:
            ren_ws.append([p.reference, p.name, "Green tariff electricity (for information)", None,
                           "Counted at the grid average in the return"])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def lga_rows(start, settings=None):
    """(scope, what, activity, unit, t CO2e) rows for the council's buildings, for the LGA tool."""
    settings = settings or EnergySettings.load()
    meters = [m for m in Meter.objects.select_related("fuel") if carbon.counted(m, settings)]
    year = carbon.summarise(meters, start, None, settings)
    rows = []
    for f in year.fuels:
        unit = "m3" if f.fuel.kind == Fuel.Kind.WATER else "kWh"
        if f.scope1:
            rows.append(("Scope 1", f.fuel.name, f.kwh, unit, f.scope1))
        if f.scope2:
            rows.append(("Scope 2", f.fuel.name, f.kwh, unit, f.scope2))
        if f.scope3:
            what = "Water supply and treatment" if f.fuel.kind == Fuel.Kind.WATER else \
                f"{f.fuel.name}: well-to-tank and transmission and distribution"
            rows.append(("Scope 3", what, f.kwh, unit, f.scope3))
        if f.fuel.kind in (Fuel.Kind.GENERATION, Fuel.Kind.EXPORT):
            rows.append(("Not counted", f.fuel.name, f.kwh, unit, f.scope1))
    return year, rows
