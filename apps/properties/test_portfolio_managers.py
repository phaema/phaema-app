# SPDX-License-Identifier: AGPL-3.0-or-later
"""Portfolio managers: they see and report on a portfolio, and change nothing they could not change before."""
import io
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from openpyxl import load_workbook

from apps.cases.models import Case, CaseType
from apps.core import access, handover
from apps.core.models import AccessArea, AuditEntry, Cover, ModuleSettings, StaffProfile
from apps.leases.models import Lease, LeaseEvent, Party
from apps.ledger.models import Charge
from apps.portal.access import sees_finance
from apps.projects.models import Project, ProjectType
from apps.properties import portfolios
from apps.properties.models import Portfolio, Property
from apps.space.models import Occupier


@pytest.fixture
def world(db, make_user):
    ModuleSettings.load()
    ModuleSettings.objects.update(rent_ledger_enabled=True, service_charges_enabled=True, maintenance_enabled=True,
                                  compliance_enabled=True, space_enabled=True)
    estates = AccessArea.objects.create(name="Patch only", code="patch-only", own_patch_finance=True)
    w = {"admin": make_user("ada", "Administrators"), "viewer": make_user("vic", "Viewers")}
    for name in ("pat", "dee", "sam", "out"):  # portfolio manager, deputy, managing surveyor, nobody in particular
        w[name] = make_user(name, "Surveyors", first_name=name.title(), last_name="Person", email=f"{name}@example.org")
        w[name].access_areas.set([estates])
    w["viewer"].access_areas.clear()
    place = Occupier.objects.create(name="Place", level="directorate")
    housing = Occupier.objects.create(name="Housing", level="department", parent=place)
    f = Portfolio.objects.create(name="Offices", manager=w["pat"], deputy=w["dee"])
    f.departments.add(place)
    site = Property.objects.create(reference="S1", name="Civic site", property_type="land", portfolio=f,
                                   managing_surveyor=w["sam"])
    unit = Property.objects.create(reference="S1-1", name="Kiosk", property_type="unit", parent=site)
    other = Portfolio.objects.create(name="Shops")
    apart = Property.objects.create(reference="S1-2", name="Shop", property_type="unit", parent=site, portfolio=other,
                                    managing_surveyor=w["sam"])
    lease = _lease("K1", unit)
    w.update(portfolio=f, other=other, site=site, unit=unit, apart=apart, lease=lease, housing=housing, place=place)
    w["charge"] = Charge.objects.create(lease=lease, kind="rent", issue_date=date(2026, 9, 1), due_date=date(2026, 9, 29),
                                        net=Decimal("250"), vat_rate=0, vat=0, gross=Decimal("250"), description="Rent")
    return w


def _lease(ref, prop, **extra):
    party, _new = Party.objects.get_or_create(name="Kiosk Ltd", defaults={"party_type": "company"})
    lease = Lease.objects.create(reference=ref, agreement_type="lease", counterparty=party, term_start=date(2020, 1, 1),
                                 annual_rent=Decimal("1000"), **extra)
    lease.properties.add(prop)
    return lease


def test_a_part_is_in_the_portfolio_of_what_it_is_part_of(world):
    assert portfolios.property_ids([world["portfolio"]]) == {world["site"].pk, world["unit"].pk}
    assert portfolios.property_ids([world["other"]]) == {world["apart"].pk}
    assert portfolios.property_ids([]) == set()


def test_the_manager_and_deputy_see_the_rent_and_do_not_act_on_it(client, world):
    AccessArea.objects.filter(code="patch-only").update(finance_actions=True)
    page, credit = reverse("ledger:account", args=[world["lease"].pk]), reverse("ledger:credit", args=[world["charge"].pk])
    data = {"reason": "Error", "amount": "10"}
    for name, sees, acts in (("pat", 200, 403), ("dee", 200, 403), ("sam", 200, 302), ("out", 403, 403)):
        client.force_login(world[name])
        found = client.get(page)
        assert found.status_code == sees, name
        assert (credit in found.content.decode()) == (acts == 302), name
        assert client.post(credit, data).status_code == acts, name
    assert Charge.objects.filter(kind="credit").count() == 1


def test_rent_needs_the_estates_or_finance_area(client, world):
    world["pat"].access_areas.clear()
    client.force_login(world["pat"])
    assert client.get(reverse("ledger:account", args=[world["lease"].pk])).status_code != 200
    page = client.get(world["portfolio"].get_absolute_url())
    assert page.status_code == 200 and page.context["p"].arrears is None and "Rent overdue" not in page.content.decode()


def test_it_gives_no_right_to_change_the_property_or_agreement(world):
    from apps.core.roles import can_edit

    assert not can_edit(world["pat"], world["site"]) and not can_edit(world["pat"], world["lease"])
    assert can_edit(world["sam"], world["site"])


def test_service_charge_years_can_be_read_and_not_changed(client, world):
    from apps.servicecharges.models import CostHeading, Schedule, ScheduleMember, ScheduleYear

    AccessArea.objects.filter(code="patch-only").update(finance_actions=True)
    schedule = Schedule.objects.create(name="Common parts")
    ScheduleMember.objects.create(schedule=schedule, lease=world["lease"])
    year = ScheduleYear.objects.create(schedule=schedule, start=date(2025, 4, 1), end=date(2026, 3, 31))
    year.budget_lines.create(heading=CostHeading.objects.first(), amount=100)
    approve = reverse("servicecharges:approve", args=[year.pk])
    client.force_login(world["pat"])
    page = client.get(year.get_absolute_url())
    assert page.status_code == 200 and approve not in page.content.decode()
    for name in ("approve", "reconcile", "issued"):
        assert client.post(reverse(f"servicecharges:{name}", args=[year.pk])).status_code == 403
    client.force_login(world["sam"])
    assert approve in client.get(year.get_absolute_url()).content.decode()
    assert client.post(approve).status_code == 302


def test_tenant_portal_accounts_stay_with_the_managing_surveyor(world):
    party = world["lease"].counterparty
    assert sees_finance(world["sam"], party) and not sees_finance(world["pat"], party)


def test_cover_carries_the_portfolio_until_it_ends(world):
    today = date.today()
    cover = Cover.objects.create(covered=world["pat"], user=world["out"], starts_on=today, ends_on=today)
    assert world["unit"].pk in access.patch_property_ids(world["out"])
    assert world["unit"].pk not in access.patch_property_ids(world["out"], acting=True)
    assert portfolios.leads(world["out"], world["portfolio"])
    cover.delete()
    assert access.patch_property_ids(world["out"]) == set()


def test_a_portfolio_no_longer_in_use_gives_nothing(world):
    Portfolio.objects.filter(pk=world["portfolio"].pk).update(active=False)
    assert access.patch_property_ids(world["pat"]) == set()


def test_rents_payable_follow_the_portfolio(world):
    held = _lease("HELD", world["unit"], direction=Lease.Direction.IN)
    assert held in access.payable_leases(world["pat"]) and held not in access.payable_leases(world["out"])


def test_the_page_shows_who_does_what(client, world):
    LeaseEvent.objects.create(lease=world["lease"], event_type="review", due_date=date.today() - timedelta(days=3),
                              title="Rent review")
    LeaseEvent.objects.create(lease=world["lease"], event_type="expiry", due_date=date.today() + timedelta(days=30),
                              title="Expiry")
    LeaseEvent.objects.create(lease=world["lease"], event_type="expiry", due_date=date.today() + timedelta(days=800),
                              title="Far off")
    Case.objects.create(case_type=CaseType.objects.first(), title="Roof", property=world["unit"], owner=world["out"])
    Case.objects.create(case_type=CaseType.objects.first(), title="Elsewhere", property=world["apart"], owner=world["out"])
    client.force_login(world["pat"])
    page = client.get(world["portfolio"].get_absolute_url())
    p, html = page.context["p"], page.content.decode()
    assert [e.title for e in p.dates] == ["Rent review", "Expiry"] and p.overdue == 1
    assert [c.title for c in p.cases] == ["Roof"] and "Elsewhere" not in html
    work = {w.person: (w.properties, w.cases, w.overdue) for w in p.workers}
    assert work == {world["sam"]: (2, 0, 1), world["out"]: (0, 1, 0)}
    assert p.arrears["total"] == Decimal("250") and "Rent overdue" in html
    client.force_login(world["out"])  # a surveyor with no part in it: the page, without the arrears
    page = client.get(world["portfolio"].get_absolute_url())
    assert page.status_code == 200 and page.context["p"].arrears is None


def test_optional_modules_and_confidential_projects_follow_each_person(client, world):
    from apps.maintenance.models import Job

    Job.objects.create(property=world["unit"], title="Blocked gutter")
    secret = Project.objects.create(name="Quiet sale", project_type=ProjectType.objects.first(), lead=world["sam"],
                                    status="active", confidential=True)
    secret.property_links.create(property=world["site"])
    url = world["portfolio"].get_absolute_url()
    client.force_login(world["pat"])
    html = client.get(url).content.decode()
    assert "Quiet sale" not in html and "Blocked gutter" not in html  # not in the maintenance access area
    assert "Quiet sale" not in "".join(_word_text(client.get(url, {"format": "docx"}).content))
    world["pat"].access_areas.add(AccessArea.objects.get(code="maintenance"))
    client.force_login(world["admin"])
    assert "Quiet sale" in client.get(url).content.decode()
    client.force_login(type(world["pat"]).objects.get(pk=world["pat"].pk))
    assert "Blocked gutter" in client.get(url).content.decode()


def _word_text(data):
    from docx import Document

    doc = Document(io.BytesIO(data))
    return [x.text for x in doc.paragraphs] + [c.text for t in doc.tables for row in t.rows for c in row.cells]


def test_the_report_in_word_and_excel(client, world):
    client.force_login(world["pat"])
    url = world["portfolio"].get_absolute_url()
    assert "?format=docx" in client.get(url).content.decode()
    text = "\n".join(_word_text(client.get(url, {"format": "docx"}).content))
    assert "Portfolio report: Offices" in text and "Pat Person" in text and "Civic site" in text
    book = load_workbook(io.BytesIO(client.get(url, {"format": "xlsx"}).content))
    assert {"Summary", "Work by person", "Properties", "Key dates", "Open cases"} <= set(book.sheetnames)
    assert [r[0].value for r in book["Properties"].iter_rows(min_row=2)] == ["S1", "S1-1"]


def test_a_junior_portfolio_manager_reads_the_page_and_has_no_report(client, world):
    StaffProfile.objects.update_or_create(user=world["pat"], defaults={"level": "junior"})
    client.force_login(type(world["pat"]).objects.get(pk=world["pat"].pk))
    url = world["portfolio"].get_absolute_url()
    assert "format=docx" not in client.get(url).content.decode()
    assert [client.get(url, {"format": f}).status_code for f in ("docx", "xlsx")] == [403, 403]


def test_who_can_open_the_pages(client, world, make_user):
    pages = [reverse("properties:portfolios"), world["portfolio"].get_absolute_url()]
    client.force_login(world["viewer"])
    assert [client.get(p).status_code for p in pages] == [200, 200]
    contact = make_user("contact")
    Occupier.objects.filter(pk=world["housing"].pk).update(liaison=contact)
    for user in (contact, make_user("nobody")):
        client.force_login(user)
        assert all(client.get(p).status_code != 200 for p in pages)


def test_requests_from_teams_in_the_departments_served(client, world):
    from apps.maintenance.models import RepairReport

    kind = CaseType.objects.first()
    asked = Case.objects.create(case_type=kind, title="More desks", occupier=world["housing"], how_received="dept")
    Case.objects.create(case_type=kind, title="Answered", occupier=world["housing"], how_received="dept", status="closed")
    Case.objects.create(case_type=kind, title="Phoned in", occupier=world["housing"], how_received="phone")
    RepairReport.objects.create(property=world["unit"], occupier=world["housing"], source="department", description="Leak")
    assert portfolios.asked(world["portfolio"], world["pat"]) == ([asked], [])  # not in the maintenance access area
    assert len(portfolios.asked(world["portfolio"], world["admin"])[1]) == 1
    client.force_login(world["pat"])
    assert "More desks" in client.get(world["portfolio"].get_absolute_url()).content.decode()
    mine = client.get("/?view=mine")
    assert [(r["portfolio"], r["requests"], r["deputy"]) for r in mine.context["portfolios"]] == [
        (world["portfolio"], 1, False)]
    assert "1 open request from its departments" in mine.content.decode()
    client.force_login(world["out"])
    assert client.get("/?view=mine").context["portfolios"] == []


def test_departments_see_whom_to_contact(client, world, make_user):
    contact = make_user("contact")
    Occupier.objects.filter(pk=world["housing"].pk).update(liaison=contact)
    client.force_login(contact)
    html = client.get(reverse("occupier:home")).content.decode()
    assert "Pat Person" in html and "pat@example.org" in html  # through the directorate it is part of
    client.force_login(world["admin"])
    assert "Pat Person" in client.get(world["housing"].get_absolute_url()).content.decode()
    world["pat"].is_active = False
    world["pat"].save()
    client.force_login(contact)
    assert "Pat Person" not in client.get(reverse("occupier:home")).content.decode()


def test_an_administrator_chooses_from_surveyors_and_administrators(client, world):
    world["admin"].is_staff = world["admin"].is_superuser = True
    world["admin"].save()
    client.force_login(world["admin"])
    page = client.get(reverse("admin:properties_portfolio_change", args=[world["other"].pk]))
    form = page.context["adminform"].form
    assert set(form.fields["manager"].queryset) == {world[k] for k in ("admin", "pat", "dee", "sam", "out")}
    assert world["housing"] in form.fields["departments"].queryset
    world["other"].manager = world["pat"]
    world["other"].save()
    assert AuditEntry.objects.filter(content_type__model="portfolio", object_id=str(world["other"].pk)).exists()


def test_the_deputy_is_someone_else(world):
    world["other"].manager = world["other"].deputy = world["pat"]
    with pytest.raises(ValidationError):
        world["other"].full_clean()


def test_handing_over_work_moves_portfolios(world):
    items = {i.key: i for i in handover.items()}
    f = world["portfolio"]
    items["portfolios"].apply(items["portfolios"].records(world["pat"]).get(), world["pat"], world["dee"])
    f.refresh_from_db()
    assert f.manager == world["dee"] and f.deputy is None
    f.deputy = world["sam"]
    f.save()
    items["portfolio_deputy"].apply(items["portfolio_deputy"].records(world["sam"]).get(), world["sam"], world["out"])
    f.refresh_from_db()
    assert f.deputy == world["out"]


def test_the_property_page_links_to_its_portfolio(client, world):
    client.force_login(world["viewer"])
    html = client.get(world["site"].get_absolute_url()).content.decode()
    assert world["portfolio"].get_absolute_url() in html and "Pat Person" in html
