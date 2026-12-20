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
