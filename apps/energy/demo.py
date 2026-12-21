# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demonstration energy and water use on the fictional Exampleton estate: monthly bills for the last three
financial years and this one so far, with illustrative conversion factors that are NOT the published government
values."""
from datetime import date, timedelta
from decimal import Decimal as D

from apps.core.dates import add_months
from apps.core.models import ModuleSettings
from apps.properties.models import Property

from . import carbon, readings
from .models import (
    CarbonTarget,
    Consumption,
    EnergyMeasure,
    EnergySettings,
    Factor,
    FactorSet,
    Fuel,
    Meter,
    MeterReading,
)
from .seed import ensure_fuels

MARK = "Illustrative demonstration factors, not the published government values. Import the published flat file " \
       "before reporting."
NOTE = "Fictional demonstration figures"

# fuel code: (direct, transmission and distribution, well-to-tank) for each year: illustrative only
FACTORS = {
    "electricity": [(0.212, 0.018, 0.050), (0.207, 0.018, 0.046), (0.207, 0.018, 0.045), (0.177, 0.016, 0.040)],
    "natural_gas": [(0.183, 0, 0.031), (0.183, 0, 0.030), (0.183, 0, 0.030), (0.183, 0, 0.030)],
    "gas_oil": [(0.257, 0, 0.061), (0.257, 0, 0.061), (0.256, 0, 0.060), (0.256, 0, 0.060)],
    "water": [(0.42, 0, 0), (0.42, 0, 0), (0.42, 0, 0), (0.41, 0, 0)],
}

# reference, fuel, meter name, who pays, kind, monthly base, winter extra, unit cost (£), yearly change
METERS = [
    ("DM-S30", "electricity", "Main incomer", "council", "main", 21000, 3500, "0.27", -0.04),
    ("DM-S30", "natural_gas", "Boiler house", "council", "main", 9000, 52000, "0.07", -0.03),
    ("DM-S30", "water", "Main supply", "council", "main", 260, 0, "3.10", 0),
    ("DM-S30", "solar_pv", "Roof array", "council", "main", 2400, -1800, "0", 0),
    ("DM-S30", "electricity", "Staff restaurant", "council", "sub", 2100, 0, "0.27", 0),
    ("DM-S02", "electricity", "Main incomer", "council", "main", 24000, 4000, "0.27", -0.02),
    ("DM-S02", "natural_gas", "Boiler house", "council", "main", 12000, 78000, "0.07", -0.01),
    ("DM-S02", "water", "Main supply", "council", "main", 300, 0, "3.10", 0),
    ("DM-N03", "electricity", "Main incomer", "council", "main", 7800, 1200, "0.28", 0),
    ("DM-N03", "gas_oil", "Oil tank", "council", "main", 1500, 21000, "0.09", 0),
    ("DM-W03", "electricity", "Main incomer", "council", "main", 7200, 1100, "0.28", -0.05),
    ("DM-W03", "natural_gas", "Boiler", "council", "main", 3000, 19000, "0.07", -0.25),
    ("DM-K03", "electricity", "Main incomer", "council", "main", 8100, 1200, "0.28", 0),
    ("DM-S07", "electricity", "Landlord supply", "recharged", "main", 6200, 900, "0.27", 0),
    ("DM-N04", "electricity", "Leisure trust supply", "tenant", "main", 52000, 6000, "0", 0),
    ("DM-N04", "natural_gas", "Leisure trust supply", "tenant", "main", 60000, 70000, "0", 0),
]
WINTER = {11: 1.0, 12: 1.0, 1: 1.0, 2: 0.9, 10: 0.6, 3: 0.6, 4: 0.3, 9: 0.2}


def load(today=None):
    today = today or date.today()
    modules = ModuleSettings.load()
    if not modules.energy_enabled:
        modules.energy_enabled = True
        modules.save()
    ensure_fuels()
    props = {p.reference: p for p in Property.objects.filter(reference__in={m[0] for m in METERS})}
    if "DM-S30" not in props or Meter.objects.filter(property__in=props.values()).exists():
        return Meter.objects.count()
    fuels = {f.code: f for f in Fuel.objects.all()}
    first = carbon.current_year(today) - 3
    for i, year in enumerate(range(first, first + 4)):
        fs, _created = FactorSet.objects.get_or_create(year=year, defaults={"source": "PHAEMA demonstration",
                                                                             "notes": MARK})
        for code, values in FACTORS.items():
            direct, td, wtt = values[i]
            Factor.objects.get_or_create(factor_set=fs, fuel=fuels[code], defaults={
                "direct": D(str(direct)), "transmission": D(str(td)), "well_to_tank": D(str(wtt))})
    settings = EnergySettings.load()
    if settings.baseline_year is None:
        settings.baseline_year = first
        settings.save()
    start = date(first, 4, 1)
    last_month = date(today.year, today.month, 1) - timedelta(days=1)
    for ref, code, name, payer, kind, base, winter, rate, change in METERS:
        if ref not in props:
            continue
        meter = Meter.objects.create(
            property=props[ref], fuel=fuels[code], name=name, kind=kind, paid_by=payer,
            reference=f"DEMO-{ref}-{code[:4].upper()}{'-SUB' if kind == 'sub' else ''}", supplier="Example Energy (fictional)" if code != "water"
            else "Example Water (fictional)", installed_on=start, half_hourly=code == "electricity" and base > 20000,
            notes=NOTE)
        month, n = start, 0
        while month <= last_month:
            end = add_months(month, 1) - timedelta(days=1)
            years_on = (month - start).days / 365.0
            factor = (1 + change) ** years_on
            quantity = (base + winter * WINTER.get(month.month, 0)) * factor
            if code == "solar_pv":  # more in summer
                quantity = base - winter * (1 - WINTER.get(month.month, 0))
            quantity = D(str(round(max(quantity, 0))))
            Consumption.objects.create(meter=meter, period_from=month, period_to=end, quantity=quantity,
                                       cost=(quantity * D(rate)).quantize(D("0.01")) if D(rate) else None,
                                       source="supplier" if meter.half_hourly else "bill",
                                       estimated=(n % 11 == 5), notes=NOTE)
            month, n = end + timedelta(days=1), n + 1
    # A gas meter read by the caretaker each month: readings rather than bills, with a gap at the end.
    small = props.get("DM-K03")
    if small is not None:
        meter = Meter.objects.create(property=small, fuel=fuels["natural_gas"], name="Boiler", kind="main",
                                     reference="DEMO-DM-K03-GAS", installed_on=start, notes=NOTE)
        value, month = D("41250"), start
        stop = add_months(date(today.year, today.month, 1), -4)
        while month <= stop:
            MeterReading.objects.create(meter=meter, read_on=month, value=value, notes=NOTE)
            value += D(str(round(1500 + 19000 * WINTER.get(month.month, 0))))
            month = add_months(month, 1)
        readings.rebuild(meter)
    _targets_and_works(props, first)
    settings.departments_see_energy = settings.departments_send_readings = True
    settings.save()
    civic = Meter.objects.filter(property=props["DM-S30"], fuel__code="electricity", kind="main").first()
    if civic is not None:  # sent by a department from a phone, waiting for the managing surveyor to check it
        from django.contrib.auth import get_user_model

        sender = get_user_model().objects.filter(username="demo.liaison").first()  # made by the space demo
        MeterReading.objects.create(meter=civic, read_on=today - timedelta(days=3), value=D("482115"),
                                    from_department=True, entered_by=sender, notes=NOTE)
    return Meter.objects.count()


def _targets_and_works(props, first):
    CarbonTarget.objects.get_or_create(name="Net zero council buildings", defaults={
        "baseline_year": first, "target_year": 2030, "reduction_pct": D("100"), "scopes": "12",
        "decision": "Cabinet, 14 May 2023, minute 41 (fictional)", "notes": NOTE})
    works = [
        ("DM-W03", "controls", "Heating controls and roof insulation", "checked", D("38000"), date(first + 1, 4, 1),
         D("48000"), D("9"), "Capital programme",
         "Energy use fell by about a sixth in the year after, a little less than expected: check the controls' settings."),
        ("DM-S30", "lighting", "LED lighting and presence controls, all floors", "funded", D("86000"), None,
         D("40000"), D("8"), "Capital programme 2026-27", ""),
        ("DM-N03", "heat_pump", "Air source heat pump to replace the oil boiler", "planned", D("185000"), None,
         D("90000"), D("28"), "Bid to the decarbonisation fund (fictional)", ""),
        ("DM-S02", "controls", "Building management system upgrade", "idea", None, None, None, None, "", ""),
    ]
    for ref, kind, title, status, cost, installed, kwh, tco2e, funding, checked in works:
        if ref in props:
            EnergyMeasure.objects.get_or_create(property=props[ref], title=title, defaults={
                "kind": kind, "status": status, "cost": cost, "installed_on": installed, "expected_kwh": kwh,
                "expected_tco2e": tco2e, "funding": funding, "checked_note": checked, "notes": NOTE})


def remove():
    EnergyMeasure.objects.filter(notes=NOTE).delete()
    CarbonTarget.objects.filter(notes=NOTE).delete()
    Meter.objects.filter(notes=NOTE).delete()
    FactorSet.objects.filter(notes=MARK).delete()
