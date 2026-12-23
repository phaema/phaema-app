# SPDX-License-Identifier: AGPL-3.0-or-later
"""What each person sees first: the finance officer's work, cases people help with, and the tenant's agreement."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.cases.models import Case, CaseType
from apps.core.models import AccessArea, ModuleSettings
from apps.leases.models import Lease, Party
from apps.ledger import billing
from apps.ledger.models import Charge, DemandRun, Receipt
from apps.properties.models import Property

TODAY = date.today()


@pytest.fixture
def world(db, make_user):
    ModuleSettings.load().save()
    ModuleSettings.objects.update(rent_ledger_enabled=True, compliance_enabled=True)
    sue, fin = make_user("sue", "Surveyors"), make_user("fin", "Surveyors")
    area = AccessArea.objects.create(name="Fin", code="fin-x", modules=["ledger", "servicecharges"], finance_actions=True)
    fin.access_areas.set([area])
    estate = Property.objects.create(reference="E1", name="Estate", property_type="estate", managing_surveyor=sue)
    block = Property.objects.create(reference="B1", name="Block", property_type="building", parent=estate)

    def let(n):
        unit = Property.objects.create(reference=f"U{n}", name=f"Unit {n}", property_type="unit", parent=block)
        lease = Lease.objects.create(reference=f"L{n}", agreement_type="lease", annual_rent=Decimal("1000"),
                                     counterparty=Party.objects.create(name=f"Tenant {n}", party_type="company"),
                                     term_start=TODAY - timedelta(days=900), term_end=TODAY + timedelta(days=900))
        lease.properties.add(unit)
        return lease

    return {"sue": sue, "fin": fin, "let": let, "leases": [let(n) for n in range(1, 5)], "block": block}


def _charge(lease, days, gross, **extra):
    gross = Decimal(gross)
    return Charge.objects.create(lease=lease, due_date=TODAY - timedelta(days=days), issue_date=TODAY, net=gross,
                                 gross=gross, description="Rent", **extra)


def test_a_finance_officer_sees_what_there_is_to_do(client, world):
    _charge(world["leases"][0], 100, "500")
    run = DemandRun.objects.create(due_from=TODAY, due_to=TODAY + timedelta(days=20), issue_date=TODAY)
    client.force_login(world["fin"])
    response = client.get("/?view=mine")
    finance, page = response.context["finance"], response.content.decode()
    assert finance["overdue"] == 500 and finance["dues_count"] == 1 and finance["waiting"]["n"] == 1
    assert "Accounts to chase: 1" in page and "Tenant 1" in page
    assert "Properties managed" not in page and "No rent overdue" not in page
    assert [i.when for i in response.context["ahead"] if i.title == "Raise rent for the next period"] == [
        run.due_to + timedelta(days=1)]


def test_only_a_finance_officer_who_manages_nothing_gets_it(client, world, make_user):
    client.force_login(world["sue"])  # manages an estate
    response = client.get("/?view=mine")
    assert "finance" not in response.context and "Properties managed" in response.content.decode()
    client.force_login(make_user("vic", "Viewers"))
    assert "finance" not in client.get("/?view=mine").context
    world["fin"].access_areas.clear()
    client.force_login(world["fin"])
    assert "finance" not in client.get("/?view=mine").context


def test_someone_in_estates_as_well_keeps_the_surveyors_dashboard(client, world):
    """A head of estates who manages nothing and is also in Finance: no finance tasks, but still the whole ledger."""
    _charge(world["leases"][0], 100, "500")
    world["fin"].access_areas.add(AccessArea.objects.create(name="Est", code="est-x", own_patch_finance=True))
    client.force_login(world["fin"])
    response = client.get("/?view=mine")
    assert "finance" not in response.context and "Accounts to chase" not in response.content.decode()
    assert not [i for i in response.context["now"] + response.context["ahead"] if i.group == "money"]
    assert client.get(reverse("ledger:credit-control")).status_code == 200


def test_cases_a_person_is_helping_with(client, world, make_user):
    helper = make_user("con", "Contributors")
    case = Case.objects.create(case_type=CaseType.objects.first(), title="Licence to alter", owner=world["sue"])
    case.contributors.add(helper)
    client.force_login(helper)
    response = client.get("/")
    assert response.context["helping"] == [case] and response.context["open_cases"] == 1
    assert "Licence to alter" in response.content.decode()


def test_overdue_accounts_are_the_same_as_checking_every_account(world):
    a, b, c, d = world["leases"]
    _charge(a, 100, "500")
    Receipt.objects.create(lease=a, received_on=TODAY, amount=Decimal("200"), payment_reference="R1")
    _charge(b, 50, "300")
    Receipt.objects.create(lease=b, received_on=TODAY, amount=Decimal("300"), payment_reference="R2")  # paid
    first = _charge(c, 80, "400")
    _charge(c, 0, "-400", credit_for=first)  # credited in full
    _charge(d, -10, "700")  # not due yet
    every = [x for x in billing.accounts(TODAY) if x.overdue > 0]
    quick = billing.overdue_accounts(TODAY)
    assert [(x.lease, x.overdue, x.balance, x.aged) for x in quick] == [
        (x.lease, x.overdue, x.balance, x.aged) for x in every] and [x.lease for x in quick] == [a]
    assert billing.overdue_accounts(TODAY, Lease.objects.filter(pk=b.pk)) == []


def test_the_energy_check_does_not_grow_with_the_estate(world, django_assert_max_num_queries):
    from apps.compliance import energy
    from apps.compliance.models import Certificate, ComplianceType, Requirement

    need = Requirement.objects.create(property=world["block"], kind=ComplianceType.objects.get(code="epc"))
    Certificate.objects.create(requirement=need, issued_on=TODAY, expires_on=TODAY + timedelta(days=900), rating="F")
    for n in range(5, 25):
        world["let"](n)
    with django_assert_max_num_queries(8):
        rows = energy.lettings(TODAY)
    assert len(rows) == 24 and all(r.status == energy.BELOW_NOW for r in rows)  # the building's certificate
    assert rows[0].premises[0].epc_property == world["block"]


def test_display_settings_are_behind_one_link_and_the_language_is_not(client, world):
    ModuleSettings.objects.update(welsh_enabled=True)
    client.force_login(world["sue"])
    page = client.get("/").content.decode()
    fold = page[page.index('id="display-settings"'):page.index("</details>", page.index('id="display-settings"'))]
    assert "/text-size/large/" in fold and "/theme/" in fold and "Cymraeg" not in fold and "Cymraeg" in page
