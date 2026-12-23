# SPDX-License-Identifier: AGPL-3.0-or-later
"""Who may take over a case, give tenants portal accounts and accept their contact changes, and what a new password
and a stranger asking for sign-in codes do."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from apps.cases import workflow
from apps.cases.models import CaseNote, CaseType
from apps.core.models import AccessArea, ModuleSettings
from apps.leases.models import CalendarFeed, Lease, Party
from apps.portal.models import ContactChange, PortalAccount, SignInCode
from apps.properties.models import Property


@pytest.fixture
def world(db, make_user):
    cache.clear()
    ModuleSettings.load()
    ModuleSettings.objects.update(tenant_portal_enabled=True, rent_ledger_enabled=True)
    manager, other = make_user("manager", "Surveyors"), make_user("other", "Surveyors")
    manager.access_areas.clear()  # make_user opens every module
    other.access_areas.clear()
    prop = Property.objects.create(reference="P1", name="Unit", property_type="unit", managing_surveyor=manager)
    tenant = Party.objects.create(name="Tenant Ltd", party_type="company")
    lease = Lease.objects.create(reference="L1", agreement_type="lease", counterparty=tenant, direction="out",
                                 term_start=date(2024, 1, 1), annual_rent=Decimal("1000"))
    lease.properties.add(prop)
    return {"manager": manager, "other": other, "admin": make_user("admin", "Administrators"), "prop": prop,
            "tenant": tenant, "lease": lease}


def _post(user, url, data):
    client = Client()
    client.force_login(user)
    return client.post(url, data)


# ------------------------------------------------------------------ cases

def test_a_case_with_confidential_notes_passes_on_only_by_its_owner(world, make_user):
    manager, other = world["manager"], world["other"]
    case = workflow.open_case(CaseType.objects.get(code="enquiry"), title="A", property=world["prop"])
    case.owner = other
    case.save()
    url = case.get_absolute_url()

    def assign(user, owner):
        _post(user, url, {"action": "assign", "owner": owner.pk if owner else ""})
        case.refresh_from_db()
        return case.owner

    assert assign(manager, manager) == manager and assign(manager, other) == other  # nothing confidential yet
    CaseNote.objects.create(case=case, text="Secret", confidential=True)
    assert assign(manager, manager) == other
    helper = make_user("helper", "Contributors")
    _post(manager, url, {"action": "assign", "contributors": [helper.pk]})  # contributors can still be chosen
    assert list(case.contributors.all()) == [helper]
    assert assign(other, None) is None
    assert assign(other, other) is None  # nobody owns it: the managing surveyor or an administrator takes it
    assert assign(manager, manager) == manager
    assert assign(world["admin"], other) == other


# ------------------------------------------------------------------ portal accounts and contact changes

def _account(user, world, **fields):
    data = {"party": world["tenant"].pk, "name": "Pat", "email": "pat@tenant.example", "active": "on", **fields}
    _post(user, "/admin/portal/portalaccount/add/", data)
    return PortalAccount.objects.filter(email=data["email"]).first()


def test_portal_accounts_follow_the_property_and_the_ledger(world):
    assert _account(world["other"], world) is None
    assert _account(world["manager"], world, finance="on") is None  # cannot see the rent
    assert not _account(world["manager"], world).finance
    PortalAccount.objects.all().delete()
    world["manager"].access_areas.add(AccessArea.objects.create(name="Patch", code="patch-x", own_patch_finance=True))
    assert _account(world["manager"], world, finance="on").finance


def test_an_account_with_finance_cannot_be_pointed_elsewhere(world):
    account = PortalAccount.objects.create(party=world["tenant"], name="Ann", email="ann@tenant.example")
    url = f"/admin/portal/portalaccount/{account.pk}/change/"
    _post(world["manager"], url, {"name": "Ann", "email": "me@evil.example"})  # active unticked
    account.refresh_from_db()
    assert account.email == "ann@tenant.example" and account.finance and not account.active
    assert _post(world["other"], url, {"name": "X"}).status_code == 403


def test_contact_changes_are_decided_by_the_managing_surveyor(world):
    change = ContactChange.objects.create(lease=world["lease"], email="new@tenant.example")
    data = {"action": "accept", "_selected_action": [change.pk]}
    _post(world["other"], "/admin/portal/contactchange/", data)
    change.refresh_from_db()
    assert change.status == "waiting"
    _post(world["manager"], "/admin/portal/contactchange/", data)
    world["lease"].refresh_from_db()
    assert world["lease"].billing_email == "new@tenant.example"


# ------------------------------------------------------------------ passwords

def test_a_new_password_ends_ai_sign_ins(world):
    from apps.ai.models import AiApp, Connection

    app = AiApp(name="App", redirect_uris=["https://app.example/cb"])
    app.new_client_id()
    app.save()
    user, now = world["manager"], timezone.now()
    connection = Connection.objects.create(user=user, app=app, scope="ai.read", resource="x", access_hash="a",
                                           access_expires=now + timedelta(hours=1), ends_at=now + timedelta(hours=9))
    user.password = make_password("same password, hashed again at sign-in")
    user.first_name = "Sam"
    user.save()
    connection.refresh_from_db()
    assert connection.is_live()
    user.set_password("a different password 42")
    user.save()
    connection.refresh_from_db()
    assert not connection.is_live() and connection.revoked_reason == "password changed"


def test_changing_a_password_offers_a_new_calendar_address(world, client):
    client.force_login(world["manager"])
    assert "calendar address" not in client.get("/account/password/done/").content.decode()
    CalendarFeed.objects.create(user=world["manager"])
    assert "Make a new calendar address" in client.get("/account/password/done/").content.decode()
    assert "calendar address" in client.get("/account/set-password/done/?reset=1").content.decode()


# ------------------------------------------------------------------ portal sign-in codes

def test_a_stranger_cannot_stop_a_tenant_signing_in(world, monkeypatch):
    from apps.portal import views

    PortalAccount.objects.create(party=world["tenant"], name="Ann", email="ann@tenant.example")
    codes, send = [], views.send_code

    def spy(account):
        row, code = send(account)
        codes.append(code)
        return row, code

    monkeypatch.setattr(views, "send_code", spy)
    ann, stranger = Client(REMOTE_ADDR="10.0.0.1"), Client(REMOTE_ADDR="10.0.0.2")
    ask = {"email": "ann@tenant.example"}
    ann.post("/tenant/sign-in/", ask)
    mine = codes[0]
    for _i in range(8):
        stranger.post("/tenant/sign-in/", ask)
    assert len(codes) == 6  # one for Ann, then five for the stranger's connection
    wrong = next(c for c in ("000000", "111111", "222222", "333333", "444444", "555555", "666666") if c not in codes)
    for _i in range(5):
        stranger.post("/tenant/sign-in/code/", {"code": wrong})
    stranger.post("/tenant/sign-in/code/", {"code": mine})  # even the right code is no use in another browser
    assert stranger.get("/tenant/").status_code == 302
    ann.post("/tenant/sign-in/", ask)
    assert len(codes) == 7  # Ann can still ask for another
    assert ann.post("/tenant/sign-in/code/", {"code": mine}).status_code == 302  # and either of hers works
    assert ann.get("/tenant/", follow=True).status_code == 200


def test_every_try_counts_even_from_an_old_copy(world):
    account = PortalAccount.objects.create(party=world["tenant"], name="Ann", email="ann@tenant.example")
    row, code = SignInCode.issue(account)
    copies = [SignInCode.objects.get(pk=row.pk) for _i in range(SignInCode.TRIES + 1)]
    wrong = "000000" if code != "000000" else "111111"
    assert not any(c.matches(wrong) for c in copies[:-1])
    assert not copies[-1].matches(code)


# ------------------------------------------------------------------ the API

def test_a_filter_that_is_not_valid_gets_a_clear_answer(world, client):
    client.force_login(world["manager"])
    for query in ("portfolio=abc", "property_type=%00"):
        assert client.get(f"/api/properties/?{query}").status_code == 400
    assert client.get("/api/properties/?property_type=unit").json()["count"] == 1


# ------------------------------------------------------------------ parties and the portal's facilities

def test_a_tenants_contact_details_follow_the_property(world, client):
    party, url = world["tenant"], f"/api/parties/{world['tenant'].pk}/"

    def patch(user, **data):
        client.force_login(user)
        return client.patch(url, data, content_type="application/json").status_code

    assert patch(world["other"], email="me@evil.example") == 403
    assert patch(world["other"], notes="Seen at the site", email="") == 200  # the email is not changed
    assert patch(world["manager"], email="new@tenant.example") == 200
    admin_page = f"/admin/leases/party/{party.pk}/change/"
    client.force_login(world["other"])
    fields = client.get(admin_page).context["adminform"].form.fields
    assert "notes" in fields and not {"email", "phone", "address"} & set(fields)
    client.force_login(world["manager"])
    assert "email" in client.get(admin_page).context["adminform"].form.fields
    Lease.objects.update(status="ended")
    assert patch(world["other"], email="old@tenant.example") == 200


def test_facilities_need_the_modules_they_show(world):
    ModuleSettings.objects.update(service_charges_enabled=True, compliance_enabled=False, maintenance_enabled=False)
    assert _account(world["manager"], world, facilities="on") is None
    world["manager"].access_areas.add(AccessArea.objects.create(name="SC", code="sc-x", modules=["servicecharges"]))
    account = _account(world["manager"], world, facilities="on")
    assert account.facilities
    world["manager"].access_areas.clear()
    _post(world["manager"], f"/admin/portal/portalaccount/{account.pk}/change/",
          {"name": "Pat", "email": "me@evil.example", "active": "on"})
    account.refresh_from_db()
    assert account.email == "pat@tenant.example" and account.facilities
