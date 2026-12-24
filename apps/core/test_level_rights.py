# SPDX-License-Identifier: AGPL-3.0-or-later
"""What each surveyor level may do beyond downloads: agreements, outcomes, sharing, works orders and giving out work."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.cases.models import Case, CaseDocument, CaseNote, CaseType
from apps.core.levels import may, order_limit
from apps.core.models import ApiToken, ModuleSettings, StaffProfile, SurveyorLevel
from apps.leases.models import Dealing, Lease, LeaseDocument, LeaseEvent, Party
from apps.maintenance import workflow
from apps.maintenance.models import Contractor, Job
from apps.portal.models import PortalAccount
from apps.properties.models import Property

RIGHTS = ("can_change_agreements", "can_record_outcomes", "can_share_with_tenants", "can_give_work")
TODAY = date.today()


def fresh(user):
    return get_user_model().objects.get(pk=user.pk)


@pytest.fixture
def world(db, make_user):
    ModuleSettings.load()
    ModuleSettings.objects.update(maintenance_enabled=True, tenant_portal_enabled=True, order_approval_limit=1000)
    w = {"admin": make_user("ada", "Administrators"), "viewer": make_user("vic", "Viewers"),
         "boss": make_user("boss", "Surveyors")}
    party = Party.objects.create(name="Kiosk Ltd", party_type="company")
    for code in ("junior", "standard", "senior"):
        user = w[code] = make_user(code, "Surveyors", first_name=code.title(), last_name="Person")
        StaffProfile.objects.update_or_create(user=user, defaults={"level": code, "supervisor": w["boss"]})
        prop = w[f"{code}_prop"] = Property.objects.create(reference=code, name=code, property_type="unit",
                                                           managing_surveyor=user)
        lease = w[f"{code}_lease"] = Lease.objects.create(
            reference=f"L-{code}", agreement_type="lease", counterparty=party, term_start=date(2020, 1, 1),
            term_end=date(2030, 1, 1), annual_rent=Decimal("1000"))
        lease.properties.add(prop)
    w["party"] = party
    return w


def test_what_each_level_starts_with(world):
    given = {p: tuple(may(world[p], r) for r in RIGHTS) for p in ("junior", "standard", "senior", "admin", "viewer")}
    assert given == {"junior": (False,) * 4, "standard": (True, True, True, False), "senior": (True,) * 4,
                     "admin": (True,) * 4, "viewer": (False,) * 4}
    assert [order_limit(world[p]) for p in ("junior", "standard", "senior", "admin")] == [0, 1000, 1000, 1000]


def test_an_administrator_sets_the_rights_on_one_page(client, world):
    world["admin"].is_staff = world["admin"].is_superuser = True
    world["admin"].save()
    client.force_login(world["admin"])
    url = reverse("admin:core_surveyorlevel_changelist")
    rows = client.get(url).context["cl"].formset
    data = {f"{rows.prefix}-TOTAL_FORMS": 3, f"{rows.prefix}-INITIAL_FORMS": 3, "_save": "Save"}
    for i, form in enumerate(rows.forms):
        data |= {f"form-{i}-id": form.instance.pk, f"form-{i}-name": form.instance.name,
                 f"form-{i}-can_record_outcomes": "on", f"form-{i}-order_limit": "250" if i == 0 else ""}
    assert client.post(url, data).status_code == 302
    level = SurveyorLevel.objects.get(code="junior")
    assert level.can_record_outcomes and not level.can_change_agreements and level.order_limit == 250


@pytest.mark.parametrize("who,ok", [("junior", False), ("standard", True)])
def test_adding_agreements_and_changing_terms(client, world, who, ok):
    lease, dealing_url = world[f"{who}_lease"], None
    entry = lease.rent_schedule.first()
    dealing = Dealing.objects.create(lease=lease, kind="charge", to_party=Party.objects.create(name="Bank", party_type="company"))
    dealing_url = reverse("leases:dealing-complete", args=[dealing.pk])
    client.force_login(world[who])
    for url in (reverse("leases:new"), reverse("leases:rent-add", args=[lease.pk]), reverse("admin:leases_lease_add")):
        assert client.get(url).status_code == (200 if ok else 403), url
    html = client.get(lease.get_absolute_url()).content.decode()
    assert (reverse("leases:rent-add", args=[lease.pk]) in html) == ok and (dealing_url in html) == ok
    assert (">Edit this agreement<" in html) == ok and ("Add notes or documents" in html) == (not ok)
    assert (reverse("leases:new") in client.get(reverse("leases:list")).content.decode()) == ok
    assert (reverse("leases:new") in client.get(world[f"{who}_prop"].get_absolute_url()).content.decode()) == ok
    assert client.post(dealing_url, {"completed_on": TODAY.isoformat()}).status_code == (302 if ok else 403)
    if not ok and entry:
        assert client.post(reverse("leases:rent-delete", args=[entry.pk])).status_code == 403


def test_a_junior_can_still_add_notes_documents_and_dates(client, world):
    lease = world["junior_lease"]
    client.force_login(world["junior"])
    page = client.get(reverse("admin:leases_lease_change", args=[lease.pk]))
    assert page.status_code == 200
    assert list(page.context["adminform"].form.fields) == ["notes"]
    editable = [f.opts.model for f in page.context["inline_admin_formsets"] if f.has_change_permission]
    assert editable == [LeaseDocument]
    data = {"notes": "Spoke to the tenant", "annual_rent": "1", "_save": "Save"}
    for inline in page.context["inline_admin_formsets"]:
        data |= {f"{inline.formset.prefix}-TOTAL_FORMS": 0, f"{inline.formset.prefix}-INITIAL_FORMS": 0}
    saved = client.post(reverse("admin:leases_lease_change", args=[lease.pk]), data)
    assert saved.status_code == 302
    lease.refresh_from_db()
    assert lease.notes == "Spoke to the tenant" and lease.annual_rent == 1000
    assert client.get(reverse("leases:event-add", args=[lease.pk])).status_code == 200


def test_the_api_follows_the_level(client, world):
    for who, status in (("junior", 403), ("standard", 200)):
        token = ApiToken(user=world[who], name="t", access=ApiToken.Access.CHANGE, expires_on=TODAY)
        key = token.issue()
        token.save()
        found = client.patch(f"/api/leases/{world[f'{who}_lease'].pk}/", {"notes": "x"},
                             content_type="application/json", headers={"Authorization": f"Bearer {key}"})
        assert found.status_code == status, found.content


@pytest.mark.parametrize("who,ok", [("junior", False), ("standard", True)])
def test_recording_outcomes(client, world, who, ok):
    lease = world[f"{who}_lease"]
    expiry = lease.events.get(event_type="expiry")
    client.force_login(world[who])
    page = client.get(expiry.get_absolute_url())
    assert ("record_outcome" in page.content.decode()) == ok and "save_details" in page.content.decode()
    assert ("does not include recording" in page.content.decode()) == (not ok)
    data = {"record_outcome": "1", "outcome": "holding_over", "notes": ""}
    assert client.post(expiry.get_absolute_url(), data).status_code == (302 if ok else 403)
    lease.refresh_from_db()
    assert lease.status == ("holding_over" if ok else "current")
    other = LeaseEvent.objects.create(lease=lease, event_type="other", title="Call", due_date=TODAY)
    assert client.post(other.get_absolute_url(), {"record_outcome": "1", "status": "done", "notes": ""}).status_code == 302
    form = client.get(reverse("admin:leases_leaseevent_change", args=[expiry.pk])).context["adminform"].form
    assert "status" not in form.fields and "assigned_to" in form.fields  # recorded on the event's own page


def test_a_supervisor_records_the_outcome_for_a_junior(client, world):
    client.force_login(world["boss"])
    for who, status in (("standard", 403), ("junior", 302)):  # a standard surveyor records their own
        event = world[f"{who}_lease"].events.get(event_type="expiry")
        html = client.get(event.get_absolute_url()).content.decode()
        assert ("record_outcome" in html) == (status == 302) and "save_details" not in html
        data = {"record_outcome": "1", "outcome": "holding_over", "notes": ""}
        assert client.post(event.get_absolute_url(), data).status_code == status
    StaffProfile.objects.update_or_create(user=world["boss"], defaults={"level": "junior"})
    client.force_login(fresh(world["boss"]))
    assert "record_outcome" not in client.get(world["junior_lease"].events.first().get_absolute_url()).content.decode()


def test_sharing_documents_with_tenants(client, world):
    for who, ok in (("junior", False), ("standard", True)):
        lease = world[f"{who}_lease"]
        doc = LeaseDocument.objects.create(lease=lease, document_type="lease",
                                           file=SimpleUploadedFile("a.pdf", b"%PDF-1.4\n%%EOF"))
        url = reverse("leases:document-share", args=[doc.pk])
        client.force_login(world[who])
        assert (url in client.get(lease.get_absolute_url()).content.decode()) == ok
        assert client.post(url, {"share": "1"}).status_code == (302 if ok else 403)
        LeaseDocument.objects.filter(pk=doc.pk).update(shared_with_tenant=True)
        assert url in client.get(lease.get_absolute_url()).content.decode()  # anyone can stop
        assert client.post(url, {"share": "0"}).status_code == 302
        doc.refresh_from_db()
        assert not doc.shared_with_tenant


def test_sharing_on_a_request_stops_tenants_not_departments(client, world):
    client.force_login(world["junior"])
    for received, status in (("portal", 403), ("dept", 302)):
        case = Case.objects.create(case_type=CaseType.objects.first(), title="Ask", property=world["junior_prop"],
                                   owner=world["junior"], how_received=received)
        doc = CaseDocument.objects.create(case=case, file=SimpleUploadedFile("a.pdf", b"%PDF-1.4\n%%EOF"), description="A")
        url = reverse("cases:document-share", args=[doc.pk])
        assert (url in client.get(case.get_absolute_url()).content.decode()) == (status == 302)
        assert client.post(url, {"share": "1"}).status_code == status


def test_tenant_accounts(client, world):
    account = PortalAccount.objects.create(party=world["party"], name="Kim", email="kim@example.org")
    add, change = reverse("admin:portal_portalaccount_add"), reverse("admin:portal_portalaccount_change", args=[account.pk])
    client.force_login(world["standard"])
    assert client.get(add).status_code == 200
    client.force_login(world["junior"])
    assert client.get(add).status_code == 403
    assert list(client.get(change).context["adminform"].form.fields) == ["active"]
    assert client.post(change, {"email": "me@example.org"}).status_code == 302
    account.refresh_from_db()
    assert not account.active and account.email == "kim@example.org"
    assert list(client.get(change).context["adminform"].form.fields) == []  # not started again


def _job(world, who, estimate, **extra):
    return Job.objects.create(property=world[f"{who}_prop"], title="Gutter", owner=world[who], estimate=estimate,
                              contractor=Contractor.objects.get_or_create(name="Fixers")[0], **extra)


def _do(client, user, job, **data):
    client.force_login(user)
    assert client.post(job.get_absolute_url(), data).status_code == 302
    job.refresh_from_db()
    return job


def test_a_juniors_orders_need_approval(client, world):
    job = _job(world, "junior", Decimal("80"))
    client.force_login(world["junior"])
    assert "Your orders need your supervisor" in client.get(job.get_absolute_url()).content.decode()
    assert _do(client, world["junior"], job, action="issue_order").status == "reported"
    assert _do(client, world["junior"], job, action="request_approval").approval_status == "pending"
    assert _do(client, world["boss"], job, action="approve", amount="80.00").approval_status == "approved"
    assert _do(client, world["junior"], job, action="issue_order").status == "ordered"
    _do(client, world["junior"], job, action="complete", cost="95")
    assert _do(client, world["junior"], job, action="close").status == "completed"  # more than was approved
    assert _do(client, world["standard"], _job(world, "standard", Decimal("80")), action="issue_order").status == "ordered"


def test_a_junior_can_order_an_emergency_without_a_price(client, world):
    job = _job(world, "junior", None, priority="emergency")
    assert _do(client, world["junior"], job, action="issue_order").status == "ordered"
    _do(client, world["junior"], job, action="complete", cost="300")
    assert _do(client, world["junior"], job, action="close").status == "completed"


def test_an_order_within_a_seniors_limit_holds_for_colleagues(client, world):
    SurveyorLevel.objects.filter(code="senior").update(order_limit=5000)
    job = _job(world, "senior", Decimal("4000"))
    assert _do(client, world["senior"], job, action="issue_order").status == "ordered"
    Job.objects.filter(pk=job.pk).update(owner=world["junior"])
    job.refresh_from_db()
    assert not workflow.needs_order_approval(job, fresh(world["junior"]))
    _do(client, world["junior"], job, action="complete", cost="4100")
    assert workflow.needs_order_approval(job, fresh(world["junior"]))
    assert workflow.needs_order_approval(job, fresh(world["standard"]))
    assert not workflow.needs_order_approval(job, fresh(world["senior"]))
    workflow.contractor_changed(job)
    assert job.ordered_amount is None


def test_a_cost_the_contractor_sends_does_not_count_as_ordered(world):
    job = _job(world, "junior", Decimal("80"), status="ordered", ordered_on=TODAY)
    workflow.complete(job, TODAY, Decimal("900"))
    assert job.ordered_amount is None and workflow.needs_order_approval(job, world["junior"])


# ------------------------------------------------------------------ giving out work

@pytest.fixture
def team(world):
    StaffProfile.objects.update_or_create(user=world["boss"], defaults={"level": "senior"})
    kind = CaseType.objects.first()
    world["case"] = Case.objects.create(case_type=kind, title="Roof", owner=world["junior"], property=world["junior_prop"])
    world["secret"] = Case.objects.create(case_type=kind, title="Dispute", owner=world["junior"])
    CaseNote.objects.create(case=world["secret"], text="x", confidential=True)
    world["event"] = LeaseEvent.objects.create(lease=world["junior_lease"], event_type="other", title="Call",
                                               due_date=TODAY + timedelta(days=5), assigned_to=world["junior"])
    world["repair"] = _job(world, "junior", Decimal("80"))
    return world


def test_a_senior_gives_out_the_teams_work(client, team):
    client.force_login(team["boss"])
    page = reverse("give-work")
    assert page in client.get(f"/?view=mine&person={team['junior'].pk}").content.decode()
    html = client.get(page, {"person": team["junior"].pk}).content.decode()
    assert "Roof" in html and "Call" in html and "Gutter" in html and "Dispute" not in html
    assert "1 case with confidential notes" in html
    work = [f"cases:{team['case'].pk}", f"cases:{team['secret'].pk}", f"lease_events:{team['event'].pk}",
            f"jobs:{team['repair'].pk}", "cases:x", "properties:1", "nonsense"]
    client.post(page, {"person": team["junior"].pk, "to": team["standard"].pk, "work": work})
    for name, field in (("case", "owner"), ("event", "assigned_to"), ("repair", "owner")):
        team[name].refresh_from_db()
        assert getattr(team[name], field) == team["standard"], name
    team["secret"].refresh_from_db()
    team["junior_prop"].refresh_from_db()
    assert team["secret"].owner == team["junior"] and team["junior_prop"].managing_surveyor == team["junior"]


def test_work_stays_within_the_team_and_what_people_can_open(client, team, make_user):
    outsider = make_user("out", "Surveyors")
    team["standard"].access_areas.clear()
    client.force_login(team["boss"])
    page = reverse("give-work")
    work = [f"cases:{team['case'].pk}", f"jobs:{team['repair'].pk}"]
    client.post(page, {"person": team["junior"].pk, "to": outsider.pk, "work": work})
    team["case"].refresh_from_db()
    assert team["case"].owner == team["junior"]
    assert client.get(page, {"person": outsider.pk}).status_code == 403
    client.post(page, {"person": team["junior"].pk, "to": team["standard"].pk, "work": work})
    team["case"].refresh_from_db()
    team["repair"].refresh_from_db()
    assert team["case"].owner == team["standard"] and team["repair"].owner == team["junior"]


def test_who_may_give_out_work(client, team, make_user):
    page = reverse("give-work")
    for who in ("junior", "standard", "senior", "viewer"):  # this senior supervises nobody
        client.force_login(team[who])
        assert client.get(page).status_code == 403, who
        assert page not in client.get("/?view=mine").content.decode()
    StaffProfile.objects.filter(user=team["boss"]).update(level="standard")
    client.force_login(fresh(team["boss"]))
    assert client.get(page).status_code == 403
