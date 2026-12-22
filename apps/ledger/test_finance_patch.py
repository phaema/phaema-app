# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finance actions keep to the patch of someone who sees only their patch."""
from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.core.models import AccessArea, ModuleSettings
from apps.leases.models import Lease, Party
from apps.ledger import billing
from apps.ledger.models import Charge
from apps.properties.models import Property


@pytest.fixture
def world(db, make_user):
    ModuleSettings.load()
    ModuleSettings.objects.update(rent_ledger_enabled=True, service_charges_enabled=True)
    officer = make_user("officer", "Surveyors")
    officer.access_areas.set([AccessArea.objects.create(name="Patch finance", code="patch-finance",
                                                        own_patch_finance=True, finance_actions=True)])
    tenant, out = Party.objects.create(name="Tenant Ltd", party_type="company"), {"officer": officer}
    for key, manager in (("mine", officer), ("theirs", None)):
        prop = Property.objects.create(reference=key, name=key, property_type="unit", managing_surveyor=manager)
        lease = Lease.objects.create(reference=key, agreement_type="lease", counterparty=tenant,
                                     term_start=date(2020, 1, 1), annual_rent=Decimal("1000"))
        lease.properties.add(prop)
        out[key] = Charge.objects.create(lease=lease, kind="rent", issue_date=date(2026, 9, 1),
                                         due_date=date(2026, 9, 29), net=Decimal("250"), vat_rate=0, vat=0,
                                         gross=Decimal("250"), description="Rent")
    return out


def test_credits_keep_to_the_patch(client, world):
    client.force_login(world["officer"])
    data = {"reason": "Error", "amount": "10"}
    assert client.post(reverse("ledger:credit", args=[world["theirs"].pk]), data).status_code == 403
    assert client.post(reverse("ledger:credit", args=[world["mine"].pk]), data).status_code == 302
    assert Charge.objects.filter(kind="credit").get().lease == world["mine"].lease


def test_raising_rent_needs_the_whole_ledger(client, world):
    client.force_login(world["officer"])
    url = reverse("ledger:run-new")
    assert client.get(url).status_code == 403 and client.post(url, {"confirm": "1"}).status_code == 403
    assert url not in client.get(reverse("ledger:home")).content.decode()
    AccessArea.objects.filter(code="patch-finance").update(modules=["ledger"])
    client.force_login(world["officer"])
    assert client.get(url).status_code == 200


def test_service_charge_years_keep_to_the_patch(client, world):
    from apps.servicecharges.models import CostHeading, Schedule, ScheduleYear

    schedule = Schedule.objects.create(name="Elsewhere")
    year = ScheduleYear.objects.create(schedule=schedule, start=date(2025, 4, 1), end=date(2026, 3, 31))
    year.budget_lines.create(heading=CostHeading.objects.first(), amount=100)
    client.force_login(world["officer"])
    for name in ("approve", "reconcile", "issued"):
        assert client.post(reverse(f"servicecharges:{name}", args=[year.pk])).status_code == 403
    year.refresh_from_db()
    assert year.status == "draft"


def test_a_credit_cannot_exceed_what_is_left(world):
    billing.credit(world["mine"], "All of it")
    with pytest.raises(ValueError):
        billing.credit(Charge.objects.get(pk=world["mine"].pk), "Again")
