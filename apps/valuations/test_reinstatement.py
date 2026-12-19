# SPDX-License-Identifier: AGPL-3.0-or-later
import io
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook, load_workbook

from apps.core.models import ModuleSettings
from apps.leases.models import Party
from apps.properties.models import Property
from apps.valuations import reinstatement
from apps.valuations.models import IndexPoint, ReinstatementCost, ValuationSettings

INDEX = "BCIS General Building Cost Index"


@pytest.fixture
def estate(db, make_user):
    modules = ModuleSettings.load()
    modules.valuation_enabled = True
    modules.save()
    surveyor = make_user("surv", "Surveyors")
    block = Property.objects.create(reference="B1", name="Block", property_type="building", gia_sqm=Decimal("1000"),
                                    managing_surveyor=surveyor)
    u1 = Property.objects.create(reference="B1-U1", name="Unit 1", property_type="unit", parent=block,
                                 gia_sqm=Decimal("300"))
    u2 = Property.objects.create(reference="B1-U2", name="Unit 2", property_type="unit", parent=block,
                                 gia_sqm=Decimal("700"))
    hall = Property.objects.create(reference="H1", name="Hall", property_type="building")
    IndexPoint.objects.create(index=INDEX, on=date(2023, 1, 1), value=Decimal("340"))
    IndexPoint.objects.create(index=INDEX, on=date(2026, 1, 1), value=Decimal("374"))
    return {"block": block, "u1": u1, "u2": u2, "hall": hall, "surveyor": surveyor,
            "admin": make_user("admin", "Administrators")}


def test_indexing_shares_and_next_assessment(estate):
    a = ReinstatementCost.objects.create(property=estate["block"], assessed_on=date(2023, 4, 1),
                                         amount=Decimal("2000000"))
    assert ValuationSettings.load().reinstatement_index == INDEX
    assert a.next_full_assessment == date(2026, 4, 1)  # three years by default
    i = reinstatement.indexed(a, date(2026, 6, 1))
    assert i.factor == Decimal("1.1000") and i.value == Decimal("2200000")
    share = reinstatement.sum_insured(estate["u1"], date(2026, 6, 1))
    assert share.source == "share" and share.share == Decimal("0.3000") and share.value == Decimal("660000")
    assert reinstatement.sum_insured(estate["hall"]).value is None
    assert [b.reference for b in reinstatement.missing()] == ["H1"]
    assert [x.property.reference for x, _i in reinstatement.due(date(2026, 3, 1))] == ["B1"]
    assert reinstatement.due(date(2025, 6, 1)) == []
    # a unit with its own figure uses it
    ReinstatementCost.objects.create(property=estate["u2"], assessed_on=date(2026, 2, 1), amount=Decimal("1500000"))
    assert reinstatement.sum_insured(estate["u2"], date(2026, 6, 1)).source == "own"
    # no index values: the assessed figure, with a note
    a.index = "Missing index"
    assert reinstatement.indexed(a, date(2026, 6, 1)).value == Decimal("2000000")
    assert "missing" in reinstatement.indexed(a, date(2026, 6, 1)).note


def test_recording_on_the_property_page(client, estate):
    url = f"/valuations/property/{estate['block'].pk}/"
    client.force_login(estate["surveyor"])
    page = client.get(url)
    assert page.status_code == 200 and "Record a reinstatement cost" in page.content.decode()
    response = client.post(url, {"action": "reinstatement", "assessed_on": "2025-04-01", "amount": "0",
                                 "method": "survey"})
    assert response.status_code == 200 and not ReinstatementCost.objects.exists()
    client.post(url, {"action": "reinstatement", "assessed_on": "2025-04-01", "amount": "2500000",
                      "method": "desktop", "floor_area_sqm": "1000", "includes_demolition": "on",
                      "includes_fees": "on", "assessed_by": "A Surveyor"})
    a = ReinstatementCost.objects.get()
    assert a.amount == Decimal("2500000") and a.rate_per_sqm == Decimal("2500") and not a.includes_vat
    page = client.get(url).content.decode()
    assert "Sum insured today" in page and "£2,500 a square metre" in page
    assert "share of the figure for B1" in client.get(f"/valuations/property/{estate['u1'].pk}/").content.decode()


def test_viewers_cannot_record(client, make_user, estate):
    client.force_login(make_user("view", "Viewers"))
    url = f"/valuations/property/{estate['block'].pk}/"
    assert "Record a reinstatement cost" not in client.get(url).content.decode()
    assert client.post(url, {"action": "reinstatement", "assessed_on": "2025-04-01", "amount": "1"}).status_code \
        == 403


def test_list_schedule_and_recharges(client, estate):
    from apps.leases.models import Lease

    ReinstatementCost.objects.create(property=estate["block"], assessed_on=date.today() - timedelta(days=1100),
                                     amount=Decimal("2000000"), includes_vat=True)
    tenant = Party.objects.create(name="Tenant Ltd")
    lease = Lease.objects.create(reference="L1", counterparty=tenant, insurance="landlord_recharged",
                                 term_start=date(2024, 1, 1))
    lease.properties.add(estate["u1"])
    client.force_login(estate["admin"])
    page = client.get("/valuations/reinstatement/").content.decode()
    assert "B1" in page and "1 building has no reinstatement cost" in page and "due within 90 days" in page
    schedule = load_workbook(io.BytesIO(client.get("/valuations/reinstatement/insurer-schedule/").content)).active
    rows = [[c.value for c in r] for r in schedule.iter_rows()]
    header = next(r for r in rows if r and r[0] == "Asset reference")
    data = rows[rows.index(header) + 1]
    assert data[0] == "B1" and data[header.index("Includes")] == "demolition, fees, VAT"
    assert client.get("/valuations/reinstatement/insurer-schedule/?format=csv").status_code == 200
    recharges = load_workbook(io.BytesIO(client.get("/valuations/reinstatement/recharges/").content)).active
    rows = [[c.value for c in r] for r in recharges.iter_rows()]
    line = next(r for r in rows if r and r[0] == "L1")
    assert "30.00% of B1 by floor area" in line[4] and float(line[6]) == 30.0
    assert "reinstatement cost due for a full assessment" in client.get("/").content.decode()


def test_import(client, estate):
    wb = Workbook()
    ws = wb.active
    ws.title = "Reinstatement costs"
    ws.append(["Asset reference", "Assessed on", "Reinstatement cost", "Method", "Includes VAT"])
    ws.append(["B1", "01/04/2025", 2100000, "Insurer's or broker's figure", "Yes"])
    ws.append(["NOPE", "01/04/2025", 100000, "", ""])
    buf = io.BytesIO()
    wb.save(buf)
    client.force_login(estate["admin"])
    response = client.post("/import/reinstatement/", {"file": SimpleUploadedFile("r.xlsx", buf.getvalue())})
    result = response.context["result"]
    assert not result.ok and "no property NOPE" in " ".join(e for r in result.rows for e in r.errors)
    ws.delete_rows(3)
    buf = io.BytesIO()
    wb.save(buf)
    response = client.post("/import/reinstatement/", {"file": SimpleUploadedFile("r.xlsx", buf.getvalue())})
    assert response.context["result"].ok, [r.errors for r in response.context["result"].rows]
    client.post("/import/reinstatement/", {"confirm": "1", "token": response.context["token"]})
    a = ReinstatementCost.objects.get()
    assert a.property == estate["block"] and a.method == "insurer" and a.includes_vat
    assert a.next_full_assessment == date(2028, 4, 1)


def test_demo(db):
    from django.core.management import call_command

    call_command("load_demo_data", verbosity=0)
    assert ReinstatementCost.objects.count() > 10 and reinstatement.missing()
    assert any(complete for *_rest, complete in reinstatement.recharged_leases())
    call_command("load_demo_data", "--reset", verbosity=0)
    assert ReinstatementCost.objects.count() > 10
