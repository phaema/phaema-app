# SPDX-License-Identifier: AGPL-3.0-or-later
"""Forms that can be read, errors that say what to do, and questions before a slip does harm."""
import logging
import re
from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.test import Client
from django.urls import path

from apps.core.models import AccessArea, ModuleSettings
from apps.leases.models import Lease, LeaseEvent, Party
from apps.maintenance.models import Contractor, Job
from apps.properties.models import Property
from phaema import urls as project_urls


@pytest.fixture
def world(db, make_user):
    settings = ModuleSettings.load()
    settings.maintenance_enabled = settings.service_charges_enabled = True
    settings.save()
    sue = make_user("sue", "Surveyors")
    shop = Property.objects.create(reference="P1", name="Shop", property_type="unit", managing_surveyor=sue)
    tenant = Party.objects.create(name="Tenant Ltd", party_type="company")
    lease = Lease.objects.create(reference="L1", agreement_type="lease", counterparty=tenant, review_basis="om_up",
                                 term_start=date(2022, 1, 1), term_end=date(2041, 12, 31), review_interval_years=5,
                                 next_review_date=date(2027, 1, 1), annual_rent=Decimal("28800"))
    lease.properties.add(shop)
    from apps.leases.workflow import sync_events

    sync_events(lease)
    return {"sue": sue, "admin": make_user("ann", "Administrators"), "shop": shop, "lease": lease,
            "review": LeaseEvent.objects.get(lease=lease, event_type="review")}


# ------------------------------------------------------------------ forms

@pytest.mark.parametrize("url", ["/cases/new/", "/maintenance/jobs/new/", "/maintenance/property/{}/surveys/new/"])
def test_every_box_has_the_design_system_class(client, world, url):
    client.force_login(world["sue"])
    page = client.get(url.format(world["shop"].pk)).content.decode()
    boxes = re.findall(r"<(?:select|textarea|input)[^>]*>", page[page.index("<main"):page.index("</main>")])
    boxes = [box for box in boxes if 'type="hidden"' not in box]
    assert len(boxes) > 5 and all('class="govuk-' in box for box in boxes)


def test_a_box_names_its_hint_and_error(client, world):
    client.force_login(world["sue"])
    page = client.post("/cases/new/", {"title": ""}).content.decode()
    box = re.search(r'<input[^>]*name="title"[^>]*>', page).group()
    assert 'aria-describedby="id_title-hint id_title-error"' in box and "govuk-input--error" in box
    assert 'id="id_title-hint"' in page and 'id="id_title-error"' in page


# ------------------------------------------------------------------ error pages

def _broken(request):
    raise ValueError("something odd")


@pytest.fixture
def broken_page(settings, monkeypatch):
    monkeypatch.setattr(project_urls, "urlpatterns", [path("broken/", _broken), *project_urls.urlpatterns])
    from django.urls import clear_url_caches

    clear_url_caches()
    yield
    clear_url_caches()


def test_refused_and_missing_pages_keep_the_menu(client, world, make_user):
    client.force_login(make_user("vic", "Viewers"))
    for url, status, words in (("/administration/", 403, "You cannot open this page"),
                               ("/leases/99999/", 404, "Page not found"), ("/nowhere/", 404, "Page not found")):
        response = client.get(url)
        page = response.content.decode()
        assert response.status_code == status and words in page and "Go to the dashboard" in page
        assert 'href="/properties/"' in page


def test_portal_visitors_get_the_portals_own_page(client, world):
    page = client.get("/tenant/nowhere/")
    assert page.status_code == 404 and "Tenant portal" in page.content.decode()
    assert "dashboard" not in page.content.decode()


def test_a_form_left_open_too_long_says_nothing_was_saved(world):
    client = Client(enforce_csrf_checks=True)
    client.force_login(world["sue"])
    response = client.post("/cases/new/", {})
    assert response.status_code == 403 and "was not saved" in response.content.decode()


def test_a_fault_shows_a_page_and_is_logged(world, broken_page):
    client, seen = Client(raise_request_exception=False), []
    handler = logging.Handler()
    handler.emit = seen.append
    logging.getLogger("django.request").addHandler(handler)
    try:
        response = client.get("/broken/")
    finally:
        logging.getLogger("django.request").removeHandler(handler)
    assert response.status_code == 500 and "Something went wrong" in response.content.decode()
    assert "something odd" not in response.content.decode() and seen[0].exc_info


# ------------------------------------------------------------------ rent reviews

def _record(client, event, **data):
    return client.post(event.get_absolute_url(), {"record_outcome": "1", "effective_from": "2027-01-01", **data})


@pytest.mark.parametrize("rent, words", [("288000", "very different"), ("25000", "upwards only"), ("2880", "upwards only")])
def test_an_unlikely_rent_is_questioned_and_can_be_confirmed(client, world, rent, words):
    client.force_login(world["sue"])
    page = _record(client, world["review"], new_rent=rent).content.decode()
    world["lease"].refresh_from_db()
    assert words in page and world["review"].__class__.objects.get(pk=world["review"].pk).is_open
    # A tick given for one figure does not carry to another.
    assert "confirm_rent" in _record(client, world["review"], new_rent=rent, confirm_rent="1.00").content.decode()
    assert _record(client, world["review"], new_rent=rent, confirm_rent=f"{Decimal(rent):.2f}").status_code == 302
    assert world["lease"].rent_schedule.get(effective_from=date(2027, 1, 1)).annual_rent == Decimal(rent)


def test_an_ordinary_rent_is_not_questioned(client, world):
    client.force_login(world["sue"])
    assert _record(client, world["review"], new_rent="32500").status_code == 302


def test_a_review_waiting_for_approval_leads_to_the_case(client, world, monkeypatch):
    from apps.cases import workflow

    client.force_login(world["sue"])
    case, _created = workflow.case_for_event(world["review"], world["sue"])
    monkeypatch.setattr(workflow, "event_blocked", lambda event: case)
    page = client.get(world["review"].get_absolute_url()).content.decode()
    assert "Go to case" in page and 'name="record_outcome"' not in page


# ------------------------------------------------------------------ jobs, users, links and the first page

def test_cancelling_a_job_needs_a_reason_and_names_the_contractor(client, world):
    client.force_login(world["sue"])
    firm = Contractor.objects.create(name="Fixit Ltd")
    job = Job.objects.create(property=world["shop"], title="Leak", owner=world["sue"], contractor=firm, status="ordered",
                             ordered_on=date(2026, 12, 1), estimate=Decimal("100"))
    client.post(job.get_absolute_url(), {"action": "cancel"})
    job.refresh_from_db()
    assert job.status == "ordered"
    page = client.post(job.get_absolute_url(), {"action": "cancel", "reason": "Tenant fixed it"}, follow=True)
    job.refresh_from_db()
    assert job.status == "cancelled" and job.cancel_reason == "Tenant fixed it"
    assert "Fixit Ltd had the works order" in page.content.decode() and "Tenant fixed it" in page.content.decode()


def _add_user(client, **data):
    profile = {f"{name}-{n}_FORMS": "0" for name in ("staff_profile", "sso_identity") for n in ("TOTAL", "INITIAL")}
    return client.post("/admin/auth/user/add/", {"username": "new.person", "password1": "a-long-Passw0rd-x",
                                                 "password2": "a-long-Passw0rd-x", **profile, **data}, follow=True)


def test_a_new_account_has_one_role_and_gaps_are_pointed_out(client, world, django_user_model):
    client.force_login(world["admin"])
    page = _add_user(client).content.decode()
    assert "has no role" in page and "has no email address" in page
    django_user_model.objects.get(username="new.person").delete()
    area = AccessArea.objects.create(name="X", code="x", modules=["maintenance"])
    role = Group.objects.get(name="Surveyors")
    page = _add_user(client, groups=role.pk, email="n@example.org", access_areas=[area.pk]).content.decode()
    person = django_user_model.objects.get(username="new.person")
    assert [g.name for g in person.groups.all()] == ["Surveyors"] and person.is_staff
    assert "has no" not in page
    form = client.get(f"/admin/auth/user/{person.pk}/change/").content.decode()
    assert re.search(rf'value="{role.pk}"[^>]*checked', form)


def test_deadlines_are_only_for_schedules_the_person_can_open(client, world, django_user_model):
    from apps.servicecharges.models import Schedule, ScheduleMember, ScheduleYear

    sue = world["sue"]
    sue.access_areas.set([AccessArea.objects.create(name="Patch", code="patch-x", modules=[], own_patch_finance=True)])
    for name, member in (("Mine", True), ("Theirs", False)):
        schedule = Schedule.objects.create(name=name)
        ScheduleYear.objects.create(schedule=schedule, start=date(2025, 4, 1), end=date(2026, 3, 31))
        if member:
            ScheduleMember.objects.create(schedule=schedule, lease=world["lease"])
    client.force_login(sue)
    listed = {d.schedule.name for d in client.get("/service-charges/").context["deadlines"]}
    assert listed == {"Mine"}


def test_contributors_start_on_their_own_work(client, world, make_user):
    client.force_login(make_user("con", "Contributors"))
    assert client.get("/").context["view"] == "mine"
