# SPDX-License-Identifier: AGPL-3.0-or-later
"""Search across PHAEMA, the lists' shared matching, and the Mine / Everyone's switch."""
from datetime import date
from decimal import Decimal

import pytest

from apps.cases.models import Case, CaseType
from apps.core.models import ModuleSettings
from apps.leases.models import Lease, LeaseEvent, Party
from apps.maintenance.models import Contractor, Job
from apps.projects.models import Project, ProjectType
from apps.properties.models import Property


@pytest.fixture
def world(db, make_user):
    ModuleSettings.load().save()
    ModuleSettings.objects.update(maintenance_enabled=True)
    sue, rob = make_user("sue", "Surveyors"), make_user("rob", "Surveyors")
    estate = Property.objects.create(reference="E1", name="Riverside Industrial Estate", property_type="estate")
    unit = Property.objects.create(reference="E1-U5", name="Unit 5", property_type="unit", parent=estate, uprn="100012345",
                                   address_line_1="Unit 5, Riverside Way", town="Exampleton", postcode="ZZ99 1RE",
                                   managing_surveyor=sue)
    other = Property.objects.create(reference="S9", name="Brook House", property_type="building", managing_surveyor=rob)
    tenant = Party.objects.create(name="Brookside Joinery", party_type="company", phone="01632 960 101")
    lease = Lease.objects.create(reference="DL-0004", agreement_type="lease", counterparty=tenant,
                                 term_start=date(2022, 1, 1), annual_rent=Decimal("17600"))
    lease.properties.add(unit)
    for ref in ("DL-0014", "DL-0040"):
        Lease.objects.create(reference=ref, agreement_type="lease", term_start=date(2020, 1, 1), annual_rent=1,
                             counterparty=Party.objects.create(name=f"Other {ref}", party_type="company")
                             ).properties.add(other)
    kind = CaseType.objects.filter(active=True).first()
    case = Case.objects.create(case_type=kind, title="New shop front", lease=lease, property=unit, owner=sue)
    job = Job.objects.create(property=unit, title="Leaking roof", owner=rob,
                             contractor=Contractor.objects.create(name="Acme Roofing"))
    return {"sue": sue, "rob": rob, "viewer": make_user("vic", "Viewers"), "unit": unit, "other": other,
            "tenant": tenant, "lease": lease, "case": case, "job": job}


def _found(client, user, text):
    client.force_login(user)
    response = client.get("/search/", {"q": text})
    assert response.status_code == 200
    return {str(g["title"]): [row["name"] for row in g["rows"]] for g in response.context["groups"]}


def test_a_tenants_name_finds_everything_about_them(client, world):
    found = _found(client, world["viewer"], "brookside")
    assert found["Tenants and other parties"] == ["Brookside Joinery"]
    assert found["Leases and licences"] == ["DL-0004 Brookside Joinery"]
    assert found["Cases"] == [world["case"].display_reference] and "Properties" not in found


@pytest.mark.parametrize("text", ["unit 5 riverside", "Riverside, unit 5", "ZZ991RE", "zz99 1re exampleton", "100012345"])
def test_words_in_any_order_and_postcodes_without_a_space(client, world, text):
    assert _found(client, world["sue"], text)["Properties"] == ["E1-U5 Unit 5"]


def test_references_without_zeros_match_only_that_number(client, world):
    assert _found(client, world["sue"], "dl-4")["Leases and licences"] == ["DL-0004 Brookside Joinery"]


@pytest.mark.parametrize("text", ["01632960101", "01632 960101", "(01632) 960 101"])
def test_phone_numbers_however_they_are_spaced(client, world, text):
    assert _found(client, world["sue"], text)["Tenants and other parties"] == ["Brookside Joinery"]


def test_a_complete_reference_opens_the_record(client, world):
    client.force_login(world["sue"])
    for thing, text in (("unit", "e1-u5"), ("lease", "DL-0004"), ("case", world["case"].display_reference),
                        ("case", world["case"].reference.lower()), ("job", world["job"].reference)):
        assert client.get("/search/", {"q": text}).headers["Location"] == world[thing].get_absolute_url()


def test_only_what_the_person_can_open(client, world, make_user):
    hidden = Project.objects.create(name="Secret riverside sale", project_type=ProjectType.objects.first(),
                                    lead=world["rob"], confidential=True)
    viewer = world["viewer"]
    viewer.access_areas.clear()  # no maintenance
    found = _found(client, viewer, "riverside")
    assert "Projects" not in found and "Repair jobs" not in _found(client, viewer, "leaking")
    for text in (hidden.display_reference, world["job"].reference):
        assert client.get("/search/", {"q": text}).status_code == 200  # searched, not opened
    assert _found(client, world["rob"], "secret")["Projects"]
    assert _found(client, world["rob"], "leaking")["Repair jobs"] == [world["job"].reference]


def test_odd_searches_are_harmless(client, world):
    for text in ("", " ", "a", ",", "%%", "\x00\x00", "(", "x" * 500, "DL-(", "DL-" + "0" * 90, "CAS-2026-" + "9" * 40, "nothing like this"):
        assert _found(client, world["sue"], text) == {}
    client.logout()
    assert client.get("/search/?q=unit").status_code == 302


def test_a_long_group_links_to_the_whole_list(client, world):
    for n in range(10):
        Property.objects.create(reference=f"G{n}", name=f"Garage {n}", property_type="unit")
    client.force_login(world["sue"])
    group = client.get("/search/?q=garage").context["groups"][0]
    assert group["total"] == 10 and len(group["rows"]) == 8
    assert client.get(group["more"]).context["paginator"].count == 10


# ------------------------------------------------------------------ lists

def _listed(client, url):
    response = client.get(url)
    return [x.pk for x in response.context["page_obj"]]


def test_mine_on_every_list(client, world):
    client.force_login(world["sue"])
    LeaseEvent.objects.all().delete()
    make = {"lease": world["lease"], "event_type": "other", "due_date": date(2027, 1, 1)}
    unassigned = LeaseEvent.objects.create(title="Nobody's", **make)
    LeaseEvent.objects.create(title="Rob's", assigned_to=world["rob"], **make)
    for url, mine in (("/properties/", [world["unit"].pk]), ("/leases/", [world["lease"].pk]),
                      ("/leases/events/", [unassigned.pk]), ("/cases/", [world["case"].pk]), ("/maintenance/jobs/", [])):
        assert _listed(client, f"{url}?whose=mine") == mine
        assert len(_listed(client, f"{url}?whose=all")) >= len(mine) and _listed(client, url) == _listed(
            client, f"{url}?whose=all")


def test_the_choice_is_remembered_but_never_changes_a_link_that_asks_for_something(client, world):
    client.force_login(world["sue"])
    chosen = client.get("/leases/?whose=mine&q=dl&keep=1")
    assert chosen.headers["Location"] == "/leases/?whose=mine&q=dl"
    assert client.get("/properties/").headers["Location"] == "/properties/?whose=mine"
    assert len(_listed(client, "/properties/?property_type=building")) == 1  # Rob's
    client.get("/leases/?whose=all&keep=1")
    assert client.get("/properties/").status_code == 200


def test_an_empty_list_says_where_else_to_look(client, world):
    client.force_login(world["sue"])
    page = client.get("/properties/?whose=mine&q=Brookside").content.decode()
    assert "Look in everyone" in page and "/search/?q=Brookside" in page


def test_the_download_follows_the_switch(client, world):
    client.force_login(world["sue"])
    text = client.get("/properties/?whose=mine&format=csv").content.decode()
    assert "E1-U5" in text and "Brook House" not in text


def test_long_lists_of_records_can_be_typed_in(client, world):
    client.force_login(world["sue"])
    page = client.get("/maintenance/jobs/new/").content.decode()
    assert page.count("data-find=") == 1 and "data-finder-js=" in page


def test_a_property_reads_with_where_it_is(world):
    assert world["unit"].pick_label == "E1-U5 – Unit 5, Riverside Way, Exampleton"
    assert world["other"].pick_label == "S9 – Brook House"
