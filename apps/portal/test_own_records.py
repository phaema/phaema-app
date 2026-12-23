# SPDX-License-Identifier: AGPL-3.0-or-later
"""When an agreement is assigned, the new tenant sees nothing from the former tenant's time in the portal."""
import time
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group, User
from django.core.files.base import ContentFile
from django.test import Client

from apps.cases.models import Case, CaseType
from apps.core.models import ModuleSettings
from apps.leases import dealings
from apps.leases.models import Dealing, DepositEntry, Lease, LeaseDocument, Party
from apps.ledger import billing
from apps.ledger.models import Charge, PaymentPlan, Receipt
from apps.maintenance.models import RepairReport
from apps.portal import access, messaging
from apps.portal.models import ContactChange, PortalAccount
from apps.properties.models import Property

pytestmark = pytest.mark.django_db
TODAY = date.today()


def _client(account):
    client = Client()
    session = client.session
    session[access.SESSION_KEY], session[access.SEEN_KEY] = account.pk, int(time.time())
    session.save()
    return client


def _charge(lease, due, amount, text, **extra):
    return Charge.objects.create(lease=lease, kind=extra.pop("kind", "rent"), description=text, issue_date=due,
                                 due_date=due, net=Decimal(amount), gross=Decimal(amount), **extra)


def _paid(lease, on, amount, ref, quoted=""):
    return Receipt.objects.create(lease=lease, received_on=on, amount=Decimal(amount), payment_reference=ref,
                                  quoted_reference=quoted)


@pytest.fixture
def world():
    s = ModuleSettings.load()
    s.tenant_portal_enabled = s.rent_ledger_enabled = s.maintenance_enabled = True
    s.save()
    staff = User.objects.create_user("sam", "sam@example.org", "a-long-test-password")
    staff.groups.add(Group.objects.get(name="Administrators"))
    old, new = (Party.objects.create(name=n, party_type="company") for n in ("Oldco Ltd", "Newco Ltd"))
    prop = Property.objects.create(reference="P1", name="Unit 1", property_type="building")
    lease = Lease.objects.create(reference="L1", counterparty=old, direction="out", term_start=date(2020, 1, 1),
                                 billing_contact_name="Olive Old", billing_email="olive@old.example")
    lease.properties.add(prop)
    olive = PortalAccount.objects.create(party=old, name="Olive", email="olive@old.example", facilities=True)
    nina = PortalAccount.objects.create(party=new, name="Nina", email="nina@new.example", facilities=True)
    messaging.from_tenant(lease, olive, "We are in difficulty")
    messaging.reply(lease, staff, "About your difficulty")
    doc = LeaseDocument.objects.create(lease=lease, document_type="lease", description="The signed lease",
                                       shared_with_tenant=True, file=ContentFile(b"%PDF-1.4", "a.pdf"))
    case = Case.objects.create(case_type=CaseType.objects.first(), title="Olive's request", lease=lease,
                               how_received="portal", portal_account=olive)
    RepairReport.objects.create(property=prop, lease=lease, source="tenant", portal_account=olive,
                                reporter_name="Olive", location="Olive's leak", description="x")
    ContactChange.objects.create(lease=lease, account=olive, contact_name="Olive Two")
    DepositEntry.objects.create(lease=lease, date=TODAY - timedelta(400), kind="received", amount=Decimal("777"))
    _charge(lease, TODAY - timedelta(100), "1000", "Former quarter")
    PaymentPlan.objects.create(lease=lease, agreed_on=TODAY - timedelta(90), amount=Decimal("1000"))
    return {"lease": lease, "old": old, "new": new, "olive": olive, "nina": nina, "staff": staff, "doc": doc,
            "case": case, "prop": prop}


def _assign(world, on=TODAY - timedelta(50)):
    dealing = Dealing.objects.create(lease=world["lease"], kind="assignment", to_party=world["new"])
    dealings.complete(dealing, completed_on=on)
    world["lease"].refresh_from_db()
    return dealing


def test_the_new_tenant_sees_nothing_from_before(world):
    lease = world["lease"]
    olive, url = _client(world["olive"]), f"/tenant/agreements/{lease.pk}/"
    before = olive.get(url).content.decode()
    for text in ("The signed lease", "Olive&#x27;s leak", "Former quarter", "£777", "Olive&#x27;s request"):
        assert text in before, text
    _assign(world)
    _charge(lease, TODAY - timedelta(10), "300", "New quarter")
    nina = _client(world["nina"])
    page = nina.get(url).content.decode()
    assert "New quarter" in page and "£300" in page
    for text in ("The signed lease", "Olive", "Former quarter", "£777", "1,000", "1,300", "olive@old.example"):
        assert text not in page, text
    assert "1,300" not in nina.get("/tenant/").content.decode()
    thread = nina.get(url + "messages/").content.decode()
    assert "difficulty" not in thread and "Olive" not in thread
    assert "Olive" not in nina.get(url + "contact/").content.decode()
    assert nina.get(f"/tenant/documents/{world['doc'].pk}/").status_code == 404
    assert nina.get(f"/tenant/requests/{world['case'].pk}/").status_code == 404
    assert olive.get(url).status_code == 302  # signed out: no agreement left


def test_the_new_tenants_own_records_and_what_staff_share_do_show(world):
    lease = world["lease"]
    _assign(world)
    nina, url = _client(world["nina"]), f"/tenant/agreements/{lease.pk}/"
    nina.post(url + "messages/", {"text": "Hello from Nina"})
    messaging.reply(lease, world["staff"], "Welcome Nina")
    thread = nina.get(url + "messages/").content.decode()
    assert "Hello from Nina" in thread and "Welcome Nina" in thread
    LeaseDocument.objects.filter(pk=world["doc"].pk).update(shared_with_tenant=True)
    assert "The signed lease" in nina.get(url).content.decode()
    # Staff keep everything, and are told where the new tenant's view begins.
    staff = Client()
    staff.force_login(world["staff"])
    text = staff.get(f"/leases/{lease.pk}/messages/").content.decode()
    assert "We are in difficulty" in text and "Newco Ltd became the tenant" in text
    assert billing.account(lease).balance == Decimal("1000")


def test_which_payments_and_credits_are_the_new_tenants(world):
    lease, former = world["lease"], world["lease"].charges.get()
    _assign(world)
    own = _charge(lease, TODAY - timedelta(10), "300", "New quarter")
    _charge(lease, TODAY - timedelta(5), "-200", "Credit for the former tenant", kind="credit", credit_for=former)
    _charge(lease, TODAY - timedelta(5), "-50", "Credit for the new tenant", kind="credit", credit_for=own)
    _paid(lease, TODAY - timedelta(4), "800", "R1", former.reference.lower())  # the former tenant pays late
    _paid(lease, TODAY - timedelta(3), "100", "R2")
    _paid(lease, TODAY - timedelta(60), "20", "R3", own.reference)  # paid ahead of completion
    account = billing.tenant_account(lease)
    assert account.balance == Decimal("130") == account.overdue
    assert billing.account(lease).balance == Decimal("130")


def test_demand_emails_leave_out_the_former_tenants_debt(world):
    from apps.ledger.emails import Demand, compose

    lease = world["lease"]
    _assign(world)
    charge = _charge(lease, TODAY + timedelta(10), "300", "New quarter")
    assert lease.billing["name"] == "" and not lease.has_billing_contact
    _subject, body = compose(Demand(lease=lease, to="nina@new.example", charges=[charge]))
    assert "overdue" not in body and "Olive" not in body


def test_never_assigned_and_put_back(world):
    lease = world["lease"]
    assert dealings.tenant_since(lease) is None and access.sent_from(lease) is None
    assert billing.tenant_account(lease).balance == billing.account(lease).balance
    _assign(world)
    assert dealings.tenant_since(lease) == TODAY - timedelta(50)
    lease.counterparty = world["old"]  # recorded by mistake and put back
    lease.save()
    assert dealings.tenant_since(lease) is None
    page = _client(world["olive"]).get(f"/tenant/agreements/{lease.pk}/").content.decode()
    assert "Former quarter" in page and "leak" in page


def test_changing_the_tenant_by_hand_also_ends_sharing(world):
    lease = world["lease"]
    lease.counterparty = world["new"]
    lease.save()
    world["doc"].refresh_from_db()
    assert not world["doc"].shared_with_tenant
    thread = _client(world["nina"]).get(f"/tenant/agreements/{lease.pk}/messages/").content.decode()
    assert "difficulty" not in thread


def test_updating_an_existing_installation(world):
    """The two data migrations: documents shared with a former tenant, and which firm sent a job's documents."""
    from importlib import import_module

    from django.apps import apps

    from apps.maintenance.models import Contractor, ContractorAccount, Job, JobDocument, JobUpdate

    _assign(world)
    LeaseDocument.objects.filter(pk=world["doc"].pk).update(
        shared_with_tenant=True, created_at=world["doc"].created_at - timedelta(days=60))
    later = LeaseDocument.objects.create(lease=world["lease"], document_type="other", shared_with_tenant=True,
                                         file=ContentFile(b"%PDF-1.4", "b.pdf"))
    import_module("apps.leases.migrations.0015_stop_sharing_with_new_tenants").stop_sharing(apps, None)
    world["doc"].refresh_from_db()
    later.refresh_from_db()
    assert not world["doc"].shared_with_tenant and later.shared_with_tenant

    firm = Contractor.objects.create(name="Fixit Ltd")
    person = ContractorAccount.objects.create(contractor=firm, name="Pat", email="pat@fixit.example")
    job = Job.objects.create(property=world["prop"], title="Gutter")
    sent = JobDocument.objects.create(job=job, description="Invoice", from_contractor=True, file="x.pdf")
    JobUpdate.objects.create(job=job, account=person, kind="completed")
    import_module("apps.maintenance.migrations.0007_who_sent_contractor_documents").say_who_sent_them(apps, None)
    sent.refresh_from_db()
    assert sent.contractor == firm
