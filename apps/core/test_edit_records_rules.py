# SPDX-License-Identifier: AGPL-3.0-or-later
"""Edit records follows the same rules as PHAEMA's own pages: whose property it is, and how outcomes are recorded."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib import admin
from django.urls import reverse

from apps.compliance.models import Certificate, ComplianceType, Requirement
from apps.core.models import ModuleSettings
from apps.core.roles import SURVEYOR_PERMISSIONS
from apps.leases.models import Lease, LeaseEvent, Party
from apps.maintenance.models import PlannedTask
from apps.properties.models import Property, SuitabilityAssessment

TODAY = date.today()

# Kinds of record surveyors may add for a property they do not manage, and why.
ANYWHERE = {
    "properties.property": "has its own check: only parts of properties they manage",
    "leases.lease": "has its own check: only on properties they manage",
    "leases.party": "shared by everyone",
    "cases.case": "anyone can open a case; its owner and the managing surveyor work on it",
    "maintenance.job": "anyone can report a repair",
    "space.buildingcost": "entered by finance officers for every building",
    "space.costsharing": "entered by finance officers for every building",
    "energy.meter": "entered by energy officers for every building",
    "energy.energymeasure": "entered by energy officers for every building",
}


@pytest.fixture
def world(db, make_user):
    ModuleSettings.load()
    ModuleSettings.objects.update(maintenance_enabled=True, compliance_enabled=True)
    w = {}
    party = Party.objects.create(name="Kiosk Ltd", party_type="company")
    for who in ("mine", "theirs"):
        user = w[f"{who}_user"] = make_user(who, "Surveyors")
        user.is_staff = True
        user.save()
        w[who] = Property.objects.create(reference=who, name=who, property_type="building", managing_surveyor=user)
        lease = w[f"{who}_lease"] = Lease.objects.create(
            reference=f"L-{who}", agreement_type="lease", counterparty=party, term_start=date(2020, 1, 1),
            term_end=TODAY + timedelta(days=900), annual_rent=Decimal("1000"))
        lease.properties.add(w[who])
        w[f"{who}_check"] = Requirement.objects.create(property=w[who], kind=ComplianceType.objects.first())
    return w


def _add(client, model, data):
    url = reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_add")
    before = model.objects.count()
    client.post(url, {**data, "_save": "1"})
    return model.objects.count() - before


def test_every_kind_of_record_a_surveyor_adds_is_checked():
    for model, page in admin.site._registry.items():
        label = model._meta.label_lower
        if f"{model._meta.app_label}.add_{model._meta.model_name}" in SURVEYOR_PERMISSIONS and label not in ANYWHERE:
            assert getattr(page, "belongs_to", ""), f"{label}: set belongs_to, or add it to ANYWHERE with the reason"
            assert model._meta.get_field(page.belongs_to)


def test_records_are_added_only_where_the_surveyor_works(client, world):
    client.force_login(world["mine_user"])
    for where, added in (("mine", 1), ("theirs", 0)):
        assert _add(client, Certificate, {
            "requirement": world[f"{where}_check"].pk, "issued_on": TODAY.isoformat(),
            "expires_on": (TODAY + timedelta(days=300)).isoformat(), "result": Certificate.Result.SATISFACTORY}) == added
        assert _add(client, SuitabilityAssessment, {
            "property": world[where].pk, "assessed_on": TODAY.isoformat(), "grade": "A"}) == added
        assert _add(client, PlannedTask, {
            "property": world[where].pk, "title": "Service", "frequency_months": 12, "category": "other",
            "next_due": TODAY.isoformat()}) == added
        assert _add(client, LeaseEvent, {
            "lease": world[f"{where}_lease"].pk, "event_type": "other", "title": "Call", "due_date": TODAY.isoformat()}) == added


def test_an_administrator_adds_them_anywhere(client, world, make_user):
    boss = make_user("ada", "Administrators")
    boss.is_staff = True
    boss.save()
    client.force_login(boss)
    assert _add(client, SuitabilityAssessment, {
        "property": world["theirs"].pk, "assessed_on": TODAY.isoformat(), "grade": "A"}) == 1


def test_a_record_cannot_be_moved_to_a_colleagues_agreement(client, world):
    event = LeaseEvent.objects.create(lease=world["mine_lease"], event_type="other", title="Call", due_date=TODAY)
    client.force_login(world["mine_user"])
    url = reverse("admin:leases_leaseevent_change", args=[event.pk])
    data = {"title": "Call back", "due_date": TODAY.isoformat(), "status": "open", "_save": "1"}
    client.post(url, {**data, "lease": world["theirs_lease"].pk})
    event.refresh_from_db()
    assert (event.lease, event.title) == (world["mine_lease"], "Call")
    client.post(url, {**data, "lease": world["mine_lease"].pk})
    event.refresh_from_db()
    assert event.title == "Call back"


def test_outcomes_and_dates_follow_the_events_own_page(client, world):
    event = world["mine_lease"].events.get(event_type="expiry")
    assert event.source  # PHAEMA made it from the agreement
    client.force_login(world["mine_user"])
    url = reverse("admin:leases_leaseevent_change", args=[event.pk])
    fields = client.get(url).context["adminform"].form.fields
    assert "assigned_to" in fields and not {"status", "completed_on", "due_date", "lease", "event_type"} & set(fields)
    was = event.due_date
    client.post(url, {"lease": event.lease_id, "event_type": "expiry", "status": "done", "outcome": "noted",
                      "due_date": (was + timedelta(days=900)).isoformat(), "_save": "1"})
    event.refresh_from_db()
    assert (event.status, event.due_date, event.outcome) == ("open", was, "noted")
