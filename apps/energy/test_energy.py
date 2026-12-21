# SPDX-License-Identifier: AGPL-3.0-or-later
import io
from datetime import date
from decimal import Decimal as D

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.core.models import AccessArea, ModuleSettings
from apps.energy import carbon, factors, readings
from apps.energy.models import Consumption, EnergySettings, Factor, FactorSet, Fuel, Meter, MeterReading
from apps.properties.models import Property


@pytest.fixture
def energy(db, make_user):
    settings = ModuleSettings.load()
    settings.energy_enabled = True
    settings.save()
    officer = make_user("officer", "Surveyors")
    officer.access_areas.add(AccessArea.objects.get(code="energy"))
    viewer = make_user("viewer", "Viewers")
    viewer.access_areas.add(AccessArea.objects.get(code="energy"))
    admin = make_user("admin", "Administrators")
    building = Property.objects.create(reference="B1", name="Civic", property_type="building", gia_sqm=D("1000"),
                                       occupation="council")
    fuels = {f.code: f for f in Fuel.objects.all()}
    fs = FactorSet.objects.create(year=2025)
    Factor.objects.create(factor_set=fs, fuel=fuels["electricity"], direct=D("0.2"), transmission=D("0.02"),
                          well_to_tank=D("0.05"))
    Factor.objects.create(factor_set=fs, fuel=fuels["natural_gas"], direct=D("0.18"), well_to_tank=D("0.03"))
    Factor.objects.create(factor_set=fs, fuel=fuels["water"], direct=D("0.4"))
    return {"officer": officer, "viewer": viewer, "admin": admin, "building": building, "fuels": fuels}


def _meter(env, code, **kw):
    return Meter.objects.create(property=kw.pop("property", env["building"]), fuel=env["fuels"][code],
                                name=kw.pop("name", code), **kw)


def _use(meter, start, end, quantity, **kw):
    return Consumption.objects.create(meter=meter, period_from=start, period_to=end, quantity=D(quantity), **kw)


def test_fuels_and_area_seeded(energy):
    assert Fuel.objects.filter(code="natural_gas", scope="1", kind="fuel").exists()
    assert AccessArea.objects.get(code="energy").modules == ["energy"]


def test_year_figures_by_scope_and_split_by_days(energy):
    elec, gas = _meter(energy, "electricity"), _meter(energy, "natural_gas")
    water = _meter(energy, "water")
    _use(elec, date(2025, 4, 1), date(2026, 3, 31), "100000", cost=D("27000"))
    # 61 days, 31 of them (March) in 2025-26 and 30 (April) in 2026-27.
    _use(gas, date(2026, 3, 1), date(2026, 4, 30), "61000", estimated=True)
    _use(water, date(2025, 4, 1), date(2026, 3, 31), "1000")
    year = carbon.property_years(energy["building"], [2025])[0]
    gas_row = next(f for f in year.fuels if f.fuel.code == "natural_gas")
    assert gas_row.kwh == D("31000.00") and gas_row.estimated
    assert year.kwh == D("131000.00") and year.water == D("1000.00")
    assert year.scope2 == D("20.000")              # 100,000 kWh x 0.2
    assert year.scope1 == D("5.580")               # 31,000 kWh x 0.18
    assert year.scope3 == D("8.330")               # 100,000 x 0.07 + 31,000 x 0.03 + 1,000 m3 x 0.4
    assert year.intensity == D("131.0") and year.carbon_m2 == D("25.6")
    assert year.cost == D("27000.00") and year.estimated
    assert not year.complete                       # gas covers only March
    # The next year falls back to the 2025 factors.
    following = carbon.property_years(energy["building"], [2026])[0]
    assert following.factor_set.year == 2025 and following.scope1 == D("5.400")


def test_sub_meters_tenant_meters_and_generation(energy):
    elec = _meter(energy, "electricity")
    _use(elec, date(2025, 4, 1), date(2026, 3, 31), "1000")
    _use(_meter(energy, "electricity", name="Kitchen", kind="sub"), date(2025, 4, 1), date(2026, 3, 31), "400")
    _use(_meter(energy, "solar_pv"), date(2025, 4, 1), date(2026, 3, 31), "300")
    _use(_meter(energy, "export"), date(2025, 4, 1), date(2026, 3, 31), "100")
    unit = Property.objects.create(reference="B1-U1", name="Shop", property_type="unit", parent=energy["building"])
    _use(_meter(energy, "electricity", property=unit, paid_by="tenant"), date(2025, 4, 1), date(2026, 3, 31), "5000")
    year = carbon.property_years(energy["building"], [2025])[0]
    assert year.kwh == D("1200.00")                # 1,000 + 300 generated - 100 exported; sub and tenant left out
    assert year.scope2 == D("0.200")
    figures = carbon.estate(2025)
    assert figures["council"].kwh == D("1200.00") and figures["tenant"].kwh == D("5000.00")
    settings = EnergySettings.load()
    settings.include_tenant_paid = True
    settings.save()
    assert carbon.estate(2025)["council"].kwh == D("6200.00") and carbon.estate(2025)["tenant"] is None


def test_readings_become_use(energy):
    meter = _meter(energy, "natural_gas")
    for day, value in ((date(2025, 4, 1), "1000"), (date(2025, 5, 1), "4000"), (date(2025, 6, 1), "3500"),
                       (date(2025, 7, 1), "5000")):
        MeterReading.objects.create(meter=meter, read_on=day, value=D(value))
    backwards = readings.rebuild(meter)
    assert [r.read_on for r in backwards] == [date(2025, 6, 1)]
    made = list(Consumption.objects.filter(meter=meter).order_by("period_from"))
    assert [(u.period_from, u.period_to, u.quantity) for u in made] == [
        (date(2025, 4, 1), date(2025, 4, 30), D("3000")), (date(2025, 6, 1), date(2025, 6, 30), D("1500"))]
    assert carbon.gaps(on=date(2026, 1, 1)) == [meter]


def _flat_file(year=2026):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["UK Government GHG Conversion Factors for Company Reporting"])
    ws.append([])
    ws.append(["ID", "Scope", "Level 1", "Level 2", "Level 3", "Level 4", "Column Text", "UOM", "GHG/Unit",
               f"GHG Conversion Factor {year}"])
    rows = [
        ("Scope 2", "UK electricity", "Electricity: UK", "Electricity: UK", "", "", "kWh", "kg CO2e", 0.18),
        ("Scope 2", "UK electricity", "Electricity: UK", "Electricity: UK", "", "", "kWh", "kg CO2", 0.17),
        ("Scope 3", "Transmission and distribution", "T&D- UK electricity", "Electricity: UK", "", "", "kWh",
         "kg CO2e", 0.016),
        ("Scope 3", "WTT- UK electricity", "WTT- UK electricity (generation)", "Electricity: UK", "", "", "kWh",
         "kg CO2e", 0.04),
        ("Scope 3", "WTT- UK electricity", "WTT- UK electricity (T&D)", "Electricity: UK", "", "", "kWh",
         "kg CO2e", 0.004),
        ("Scope 1", "Fuels", "Gaseous fuels", "Natural gas", "", "Gross CV", "kWh", "kg CO2e", 0.183),
        ("Scope 1", "Fuels", "Gaseous fuels", "Natural gas", "", "Net CV", "kWh", "kg CO2e", 0.202),
        ("Scope 3", "WTT- fuels", "WTT- gaseous fuels", "Natural gas", "", "Gross CV", "kWh", "kg CO2e", 0.03),
        ("Scope 3", "Water supply", "Water supply", "", "", "", "cubic metres", "kg CO2e", 0.15),
        ("Scope 3", "Water treatment", "Water treatment", "", "", "", "cubic metres", "kg CO2e", 0.27),
    ]
    for n, row in enumerate(rows, start=1):
        ws.append([n, *row])
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return out


def test_import_the_government_flat_file(energy):
    result = factors.import_file(_flat_file())
    assert result.factor_set.year == 2026 and result.rows == 10
    fuels = energy["fuels"]
    elec = Factor.objects.get(factor_set=result.factor_set, fuel=fuels["electricity"])
    assert (elec.direct, elec.transmission, elec.well_to_tank) == (D("0.18"), D("0.016"), D("0.044"))
    gas = Factor.objects.get(factor_set=result.factor_set, fuel=fuels["natural_gas"])
    assert (gas.direct, gas.well_to_tank) == (D("0.183"), D("0.03"))
    assert Factor.objects.get(factor_set=result.factor_set, fuel=fuels["water"]).direct == D("0.42")
    assert (fuels["gas_oil"], "direct") in result.missing
    with pytest.raises(ValueError):
        factors.import_file(_flat_file())          # already there
    # Replacing clears the old note and every old figure, including fuels the file does not give.
    fs = result.factor_set
    fs.notes = "Illustrative demonstration factors"
    fs.save()
    Factor.objects.create(factor_set=fs, fuel=fuels["gas_oil"], direct=D("9"))
    replaced = factors.import_file(_flat_file(), replace=True)
    replaced.factor_set.refresh_from_db()
    assert replaced.factor_set.notes == ""
    assert not Factor.objects.filter(factor_set=fs, fuel=fuels["gas_oil"]).exists()
    assert Factor.objects.get(factor_set=fs, fuel=fuels["electricity"]).direct == D("0.18")
    with pytest.raises(ValueError):
        factors.import_file(_empty_workbook())


def _empty_workbook():
    from openpyxl import Workbook

    out = io.BytesIO()
    Workbook().save(out)
    out.seek(0)
    return out


def test_pages_and_permissions(client, energy):
    building = energy["building"]
    url = f"/energy/property/{building.pk}/"
    client.force_login(energy["officer"])
    assert client.get("/energy/").status_code == 200
    client.post(url, {"action": "add_meter", "meter-fuel": energy["fuels"]["electricity"].pk, "meter-name": "Main",
                      "meter-kind": "main", "meter-paid_by": "council"})
    meter = Meter.objects.get(property=building)
    client.post(url, {"action": "add_use", "meter": meter.pk, f"use{meter.pk}-period_from": "2025-04-01",
                      f"use{meter.pk}-period_to": "2026-03-31", f"use{meter.pk}-quantity": "50000",
                      f"use{meter.pk}-source": "bill"})
    client.post(url, {"action": "add_reading", "meter": meter.pk, f"reading{meter.pk}-read_on": "2026-04-01",
                      f"reading{meter.pk}-value": "100"})
    client.post(url, {"action": "add_reading", "meter": meter.pk, f"reading{meter.pk}-read_on": "2026-05-01",
                      f"reading{meter.pk}-value": "900"})
    assert meter.consumption.count() == 2
    page = client.get(url).content.decode()
    assert "2025-26" in page and "50,000" in page
    estate = client.get("/energy/?year=2025").content.decode()
    assert "10.0" in estate                        # 50,000 kWh x 0.2 = 10 tonnes, scope 2
    assert client.get("/energy/conversion-factors/").status_code == 403
    # A viewer sees but cannot record.
    client.force_login(energy["viewer"])
    assert client.get(url).status_code == 200
    assert client.post(url, {"action": "delete_reading", "meter": meter.pk,
                             "reading": meter.readings.first().pk}).status_code == 403
    # Administrators import factors.
    client.force_login(energy["admin"])
    upload = SimpleUploadedFile("flat.xlsx", _flat_file().read())
    response = client.post("/energy/conversion-factors/", {"file": upload})
    assert "2026 factors imported" in response.content.decode()
    # Switched off: not found.
    settings = ModuleSettings.load()
    settings.energy_enabled = False
    settings.save()
    assert client.get("/energy/").status_code == 404


def test_people_without_the_area_are_refused(client, energy, make_user):
    user = make_user("estates", "Surveyors")
    user.access_areas.remove(AccessArea.objects.get(code="energy"))  # new people start in every area
    client.force_login(user)
    assert client.get("/energy/").status_code == 403


def test_demo_data(energy):
    Property.objects.create(reference="DM-S30", name="Civic Centre", property_type="building", gia_sqm=D("3650"))
    from apps.energy import demo

    assert demo.load(date(2026, 12, 20)) > 0
    figures = carbon.estate(2025)
    assert figures["council"].kwh > 0 and figures["council"].scope2 > 0
    assert FactorSet.objects.filter(notes=demo.MARK).count() == 3  # 2025 was already there
    demo.remove()
    assert not Meter.objects.filter(notes=demo.NOTE).exists()


def _workbook(meters=(), uses=()):
    from openpyxl import Workbook

    from apps.energy.importing import MeterSheet, UseSheet

    wb = Workbook()
    wb.remove(wb.active)
    for sheet, rows in ((MeterSheet, meters), (UseSheet, uses)):
        if rows:
            ws = wb.create_sheet(sheet.name)
            ws.append([c.heading for c in sheet.columns])
            for row in rows:
                ws.append(row)
    out = io.BytesIO()
    wb.save(out)
    return SimpleUploadedFile("energy.xlsx", out.getvalue())


def test_import_meters_and_use(energy):
    from apps.energy.importing import EnergyWorkbook

    existing = _meter(energy, "natural_gas", reference="G-1")
    upload = _workbook(
        meters=[["E-1", "B1", "Grid electricity", "Main incomer", "Main meter (counted)", "The council"]],
        uses=[["E-1", "01/04/2025", "30/04/2025", "1000", "270", "Supplier or bureau file", "No"],
              ["G-1", "01/04/2025", "30/04/2025", "5000", "", "Bill", "Yes"]])
    wb = EnergyWorkbook()
    result, prepared = wb.validate(upload)
    assert result.ok, [r.errors for r in result.rows]
    wb.apply(prepared)
    meter = Meter.objects.get(reference="E-1")
    assert meter.property == energy["building"] and meter.fuel.code == "electricity"
    assert meter.consumption.get().quantity == D("1000")
    gas = existing.consumption.get()
    assert gas.estimated and gas.source == "bill"
    # The same rows again update rather than add; an overlapping period is flagged; unknown meters are refused.
    again = _workbook(uses=[["G-1", "01/04/2025", "30/04/2025", "5200", "", "Bill", "Yes"],
                            ["G-1", "15/04/2025", "15/05/2025", "100", "", "Bill", "No"],
                            ["X-9", "01/04/2025", "30/04/2025", "1", "", "", ""]])
    result, prepared = EnergyWorkbook().validate(again)
    rows = result.rows
    assert rows[0].action == "update" and "Quantity" in rows[0].changed
    assert any("overlaps" in w for w in rows[1].warnings)
    assert any("no meter with the number X-9" in e for e in rows[2].errors)


def test_per_person_export_and_dashboard(client, energy):
    from apps.space.models import Headcount, Occupier

    elec = _meter(energy, "electricity")
    _use(elec, date(2025, 4, 1), date(2026, 3, 31), "50000", cost=D("13500"))
    occupier = Occupier.objects.create(name="Planning")
    Headcount.objects.create(building=energy["building"], occupier=occupier, counted_on=date(2025, 6, 1), people=40)
    Headcount.objects.create(building=energy["building"], occupier=occupier, counted_on=date(2026, 2, 1), people=50)
    Headcount.objects.create(building=energy["building"], occupier=occupier, counted_on=date(2026, 6, 1), people=90)
    assert carbon.people(energy["building"], 2025) == 50
    year = carbon.property_years(energy["building"], [2025])[0]
    assert carbon.per_person(year, 50) == D("1000")
    client.force_login(energy["admin"])
    response = client.get("/energy/download/?year=2025")
    assert response["Content-Type"].startswith("application/vnd.openxmlformats")
    from openpyxl import load_workbook

    ws = load_workbook(io.BytesIO(response.content)).active
    headings = [c.value for c in ws[1]]
    row = dict(zip(headings, [c.value for c in ws[2]]))
    assert row["Asset reference"] == "B1" and row["People"] == 50 and row["kWh per person"] == 1000
    assert client.get("/energy/download/?year=2025&format=csv").status_code == 200
    page = client.get(f"/energy/property/{energy['building'].pk}/").content.decode()
    assert "kWh per person" in page and "50 people" in page
    assert 'data-panel="estate-energy"' in client.get("/").content.decode()
    # The import hub offers the workbook, with a template, and its upload page tries a file first.
    assert "Meters and energy use" in client.get("/import/").content.decode()
    assert client.get("/import/energy/template.xlsx").status_code == 200
    assert client.get("/import/energy/").status_code == 200


def test_targets_and_works(client, energy):
    from apps.energy.models import CarbonTarget, EnergyMeasure

    elec = _meter(energy, "electricity")
    # 100,000 kWh a year in 2023-24 and 2024-25; 80,000 in 2025-26, after LED lighting on 1 April 2025.
    for start, quantity in ((2023, "100000"), (2024, "100000"), (2025, "80000")):
        _use(elec, date(start, 4, 1), date(start + 1, 3, 31), quantity)
    target = CarbonTarget.objects.create(name="Net zero", baseline_year=2023, target_year=2030,
                                         reduction_pct=D("100"))
    p = carbon.target_progress(target, on=date(2026, 12, 20))
    # The 2025 factors are used for every year here (the latest earlier set, or else the earliest).
    assert p.baseline.label == "2023-24" and p.latest.label == "2025-26"
    assert p.latest_value == D("16.0") and p.reduced_pct == D("20.0")
    assert p.path_value == D("14.3") and not p.on_track   # 20 - 20 x 2/7
    work = EnergyMeasure.objects.create(property=energy["building"], kind="lighting", title="Office lighting upgrade",
                                        status="installed", installed_on=date(2025, 4, 1), expected_kwh=D("15000"))
    check = carbon.check_measure(work, on=date(2026, 6, 1))
    assert (check.before, check.after, check.saving, check.saving_pct) == (D("100000.00"), D("80000.00"),
                                                                          D("20000.00"), D("20.0"))
    assert check.complete
    assert carbon.check_measure(work, on=date(2025, 12, 1)) is None    # not a year yet
    lines = "\n".join(carbon.health_lines(date(2026, 12, 20)))
    assert "# Energy and carbon" in lines and "Net zero: 16.0 tonnes" in lines and "behind" in lines
    client.force_login(energy["officer"])
    page = client.get("/energy/").content.decode()
    assert "Net zero" in page and "Behind" in page
    url = f"/energy/property/{energy['building'].pk}/"
    assert "20,000 kWh (20.0%) less" in client.get(url).content.decode()
    client.post(url, {"action": "add_measure", "measure-kind": "solar", "measure-title": "Roof solar",
                      "measure-status": "installed"})
    assert not EnergyMeasure.objects.filter(title="Roof solar").exists()   # installed needs a date
    client.post(url, {"action": "add_measure", "measure-kind": "solar", "measure-title": "Roof solar",
                      "measure-status": "planned", "measure-expected_kwh": "12000"})
    assert EnergyMeasure.objects.get(title="Roof solar").created_by == energy["officer"]
    works = client.get("/energy/works/?status=planned").content.decode()
    assert "Roof solar" in works and "Office lighting upgrade" not in works
    assert client.get("/energy/works/?format=xlsx").status_code == 200


# ------------------------------------------------------------------ annual returns

def test_welsh_return_categories_grouping_and_tiers(energy, client):
    from openpyxl import load_workbook

    from apps.energy import returns
    from apps.leases.models import Lease, Party

    year = (date(2025, 4, 1), date(2026, 3, 31))
    _use(_meter(energy, "electricity"), *year, "100000")
    _use(_meter(energy, "natural_gas"), *year, "50000", source="estimate", estimated=True)
    _use(_meter(energy, "water"), *year, "1000")
    small1 = Property.objects.create(reference="S1", name="Hut", property_type="building", gia_sqm=D("200"),
                                     occupation="council")
    small2 = Property.objects.create(reference="S2", name="Store", property_type="building", gia_sqm=D("300"),
                                     tenure="leasehold", occupation="council")
    _use(_meter(energy, "electricity", property=small1), *year, "5000")
    _use(_meter(energy, "electricity", property=small2), *year, "7000")
    # Let buildings: to a public body (included), to a business (left out), tenant pays (left out).
    public = Property.objects.create(reference="L1", name="Clinic", property_type="building", gia_sqm=D("800"),
                                     occupation="let")
    shop = Property.objects.create(reference="L2", name="Shop", property_type="building", gia_sqm=D("900"),
                                   occupation="let")
    tenant_pays = Property.objects.create(reference="L3", name="Unit", property_type="building",
                                          gia_sqm=D("900"), occupation="let")
    for prop, kind in ((public, "public"), (shop, "company")):
        lease = Lease.objects.create(reference=f"LE-{prop.reference}", term_start=date(2020, 1, 1),
                                     counterparty=Party.objects.create(name=f"{prop.name} tenant", party_type=kind))
        lease.properties.add(prop)
        _use(_meter(energy, "electricity", property=prop, paid_by="recharged"), *year, "20000")
    _use(_meter(energy, "electricity", property=tenant_pays, paid_by="tenant"), *year, "30000")
    solar = _meter(energy, "solar_pv")
    _use(solar, *year, "4000")

    sites, generation, left = returns.welsh(2025)
    cats = {s.prop.reference: s.category for s in sites}
    assert cats == {"B1": returns.OWN, "S1": returns.OWN, "S2": returns.LEASED_IN, "L1": returns.LET_PUBLIC}
    assert {x.prop.reference for x in left} == {"L2", "L3"}
    assert generation[0].generated == D("4000.00")
    b1 = next(s for s in sites if s.prop.reference == "B1")
    assert b1.tiers == {"Grid electricity": "3", "Natural gas": "1 or 2 (estimated: say how)", "Water": "3",
                        "Solar PV generated": "3"}

    fuels, rows = returns.welsh_rows(sites)
    assert [f.name for f in fuels] == ["Grid electricity", "Natural gas"]
    by_ref = {r[1]: r for r in rows}
    assert by_ref["B1"][8:10] == [D("100000.00"), D("50000.00")]
    assert by_ref["B1"][10:13] == [D("1000.00"), D("950.00"), D("4000.00")]
    grouped = [r for r in rows if r[1] == ""]  # S1 and S2 are 500 m² or less, in different categories
    assert sorted((r[0], r[7], r[6]) for r in grouped) == [(returns.LEASED_IN, 1, D("300.00")),
                                                           (returns.OWN, 1, D("200.00"))]

    client.force_login(energy["officer"])
    page = client.get("/energy/annual-return/?year=2025")
    assert page.status_code == 200 and "2 let buildings left out" in page.content.decode()
    wb = load_workbook(io.BytesIO(client.get("/energy/annual-return/?year=2025&format=welsh").content))
    assert wb.sheetnames == ["Notes", "Site information", "Buildings", "Water", "Renewables", "Left out"]
    buildings = [[c.value for c in r] for r in wb["Buildings"].iter_rows()]
    assert buildings[0][3:5] == ["Grid electricity (kWh)", "Natural gas (kWh)"]
    b1 = next(r for r in buildings if r[1] == "B1")
    assert b1[3:5] == [100000, 50000] and "Natural gas: 1 or 2" in b1[5]
    assert [c.value for c in wb["Water"][2]][3:] == [1000, 950]
    assert [c.value for c in wb["Renewables"][2]][3:6] == [4000, 0, 4000]
    assert {r[0].value for r in wb["Left out"].iter_rows(min_row=2)} == {"L2", "L3"}
    csv = client.get("/energy/annual-return/?year=2025&format=welsh-csv").content.decode()
    assert csv.lstrip("\ufeff").startswith("Ownership category") and "Water treatment m³ (95% of supply)" in csv
    lga = client.get("/energy/annual-return/?year=2025&format=lga").content.decode()
    assert "Downstream leased assets,Grid electricity" in lga and "Council buildings,Natural gas" in lga


def test_return_needs_the_module_area(energy, client, make_user):
    user = make_user("other", "Surveyors")
    user.access_areas.remove(AccessArea.objects.get(code="energy"))  # new people start in every area
    client.force_login(user)
    assert client.get("/energy/annual-return/").status_code == 403
