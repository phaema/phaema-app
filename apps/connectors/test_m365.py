# SPDX-License-Identifier: AGPL-3.0-or-later
"""Microsoft 365 stage 2 (email from the shared mailbox) and stage 3 (key dates in calendars).

Microsoft Graph is never called: graph.call and the token request are replaced, and what PHAEMA would have sent is
checked instead."""
import io
import json
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core import mail
from django.core.mail import EmailMultiAlternatives
from django.urls import reverse

from apps.cases.models import Case, CaseType
from apps.compliance.models import Certificate, ComplianceType, Requirement
from apps.connectors import graph, outlook
from apps.connectors.models import OutlookEntry
from apps.core import keydates, notify
from apps.core.models import ModuleSettings, OutgoingEmail
from apps.leases.models import CalendarFeed, Lease, LeaseDocument, Party
from apps.maintenance.models import PlannedTask
from apps.properties.models import Property

TODAY = date.today()


@pytest.fixture
def m365(settings):
    """Microsoft 365 set up by the installer (not yet switched on)."""
    settings.PHAEMA_M365_TENANT_ID = "contoso-tenant"
    settings.PHAEMA_M365_CLIENT_ID = "app-id"
    settings.PHAEMA_M365_CLIENT_SECRET = "secret"
    settings.PHAEMA_M365_MAILBOX = "estates@council.example"
    settings.PHAEMA_M365_CALENDAR_MAILBOX = ""
    settings.PHAEMA_BASE_URL = "https://phaema.council.example"
    return settings


@pytest.fixture
def calls(monkeypatch):
    """Record every Graph call; POSTs to the calendar return a new id."""
    made = []

    def fake(method, path, payload=None, doing="", retry=True):
        made.append((method, path, payload))
        if method == "POST" and path.endswith("/calendar/events"):
            return {"id": f"evt-{len(made)}"}
        return {}

    monkeypatch.setattr(graph, "call", fake)
    return made


def switch(**flags):
    s = ModuleSettings.load()
    for name, value in flags.items():
        setattr(s, name, value)
    s.save()


# ---------------------------------------------------------------- settings

def test_nothing_happens_until_set_up_and_switched_on(db, settings):
    settings.PHAEMA_M365_MAILBOX = ""
    assert not graph.configured() and not graph.mail_on() and not graph.calendar_on()


def test_single_sign_on_registration_is_reused(db, settings):
    settings.PHAEMA_M365_TENANT_ID = settings.PHAEMA_M365_CLIENT_ID = settings.PHAEMA_M365_CLIENT_SECRET = ""
    settings.PHAEMA_SSO_ISSUER = "https://login.microsoftonline.com/abc-123/v2.0"
    settings.PHAEMA_SSO_CLIENT_ID, settings.PHAEMA_SSO_CLIENT_SECRET = "sso-app", "sso-secret"
    settings.PHAEMA_M365_MAILBOX = "estates@council.example"
    assert (graph.tenant(), graph.client_id(), graph.client_secret()) == ("abc-123", "sso-app", "sso-secret")
    assert graph.configured() and not graph.mail_on()
    switch(m365_mail_enabled=True)
    assert graph.mail_on()


def test_token_is_fetched_once_and_kept(db, m365, monkeypatch):
    asked = []

    class Reply(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(request, timeout=None):
        asked.append(request.full_url)
        if "oauth2" in request.full_url:
            assert b"grant_type=client_credentials" in request.data
            return Reply(json.dumps({"access_token": "tok", "expires_in": 3600}).encode())
        assert request.headers["Authorization"] == "Bearer tok"
        return Reply(b"")

    monkeypatch.setattr(graph.urllib.request, "urlopen", fake_urlopen)
    graph.send_mail(["a@example.org"], "One", "Body")
    graph.send_mail(["b@example.org"], "Two", "Body")
    assert sum("oauth2" in u for u in asked) == 1
    assert asked[-1] == "https://graph.microsoft.com/v1.0/users/estates@council.example/sendMail"


def test_a_refusal_is_explained(db, m365, monkeypatch):
    def refuse(request, timeout=None):
        raise graph.urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, io.BytesIO(
            json.dumps({"error": {"code": "ErrorAccessDenied", "message": "Access is denied."}}).encode()))

    monkeypatch.setattr(graph, "_token", lambda: "tok")
    monkeypatch.setattr(graph.urllib.request, "urlopen", refuse)
    with pytest.raises(graph.GraphError, match=r"refused to send an email from estates@council.example \(403\)"):
        graph.send_mail(["a@example.org"], "Hello", "Body")


# ---------------------------------------------------------------- stage 2: email

def test_emails_go_the_usual_way_until_switched_on(db, m365, settings, calls):
    settings.EMAIL_BACKEND = "apps.connectors.mail.EmailBackend"
    settings.PHAEMA_FALLBACK_EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    mail.send_mail("Reminder", "Text", None, ["sue@example.org"])
    assert len(mail.outbox) == 1 and calls == []


def test_emails_come_from_the_shared_mailbox(db, m365, settings, calls):
    settings.EMAIL_BACKEND = "apps.connectors.mail.EmailBackend"
    switch(m365_mail_enabled=True)
    message = EmailMultiAlternatives("Rent review due", "Plain text", None, ["sue@example.org"], cc=["ann@example.org"],
                                     reply_to=["help@council.example"])
    message.attach_alternative("<p>HTML text</p>", "text/html")
    message.attach("schedule.csv", "a,b\n1,2\n", "text/csv")
    assert message.send() == 1
    method, path, payload = calls[0]
    assert (method, path) == ("POST", "/users/estates@council.example/sendMail")
    sent = payload["message"]
    assert payload["saveToSentItems"] is True
    assert sent["subject"] == "Rent review due" and sent["body"] == {"contentType": "HTML",
                                                                      "content": "<p>HTML text</p>"}
    assert sent["toRecipients"] == [{"emailAddress": {"address": "sue@example.org"}}]
    assert sent["ccRecipients"][0]["emailAddress"]["address"] == "ann@example.org"
    assert sent["replyTo"][0]["emailAddress"]["address"] == "help@council.example"
    assert sent["attachments"][0]["name"] == "schedule.csv"
    assert len(mail.outbox) == 0


def test_a_refused_email_is_not_sent_another_way(db, m365, settings, monkeypatch):
    settings.EMAIL_BACKEND = "apps.connectors.mail.EmailBackend"
    settings.PHAEMA_FALLBACK_EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    switch(m365_mail_enabled=True)

    def refuse(*a, **k):
        raise graph.GraphError("Microsoft 365 refused to send an email (403).")

    monkeypatch.setattr(graph, "call", refuse)
    with pytest.raises(graph.GraphError):
        mail.send_mail("Hello", "Text", None, ["sue@example.org"])
    assert mail.send_mail("Hello", "Text", None, ["sue@example.org"], fail_silently=True) == 0
    assert len(mail.outbox) == 0


def test_tenant_emails_use_the_shared_mailbox_before_notify(db, m365, settings, calls, monkeypatch):
    settings.PHAEMA_NOTIFY_API_KEY = settings.PHAEMA_NOTIFY_TEMPLATE_ID = ""
    assert not notify.can_send()
    switch(m365_mail_enabled=True)
    assert notify.can_send()
    email = OutgoingEmail.objects.create(to="tenant@example.org", subject="Your demand", body="Recorded text")
    notify.send(email, body="Secret text")
    email.refresh_from_db()
    assert email.status == OutgoingEmail.Status.SENT and email.sent_at
    assert calls[0][2]["message"]["body"]["content"] == "Secret text"

    def refuse(*a, **k):
        raise graph.GraphError("Microsoft 365 refused to send an email (403).")

    monkeypatch.setattr(graph, "call", refuse)
    second = notify.send(OutgoingEmail.objects.create(to="tenant@example.org", subject="Again", body="x"))
    assert second.status == OutgoingEmail.Status.FAILED and "403" in second.error


# ---------------------------------------------------------------- stage 3: key dates

@pytest.fixture
def estate(make_user):
    sue = make_user("sue", "Surveyors", email="sue@example.org")
    tom = make_user("tom", "Surveyors", email="tom@example.org")
    mine = Property.objects.create(reference="P1", name="Shop", property_type="unit", managing_surveyor=sue)
    other = Property.objects.create(reference="P2", name="Depot", property_type="building", managing_surveyor=tom)
    tenant = Party.objects.create(name="Tenant Ltd", party_type="company")
    lease = Lease.objects.create(
        reference="L1", agreement_type="lease", counterparty=tenant, term_start=date(2022, 3, 25),
        term_end=date(2032, 3, 24), annual_rent=Decimal("12000"), rent_frequency="quarter_days",
        review_basis="om_up", review_interval_years=5, next_review_date=TODAY + timedelta(days=60))
    lease.properties.add(mine)
    lease.events.update(assigned_to=sue)
    case = Case.objects.create(case_type=CaseType.objects.get(code="alterations"), title="New shop front",
                               property=mine, owner=sue, target_date=TODAY + timedelta(days=20))
    Case.objects.create(case_type=CaseType.objects.get(code="alterations"), title="Depot fence", property=other,
                        owner=tom, target_date=TODAY + timedelta(days=25))
    LeaseDocument.objects.create(lease=lease, document_type="lease", description="Counterpart lease",
                                 review_date=TODAY + timedelta(days=90),
                                 file="leases/l1.pdf")
    gas = Requirement.objects.create(property=mine, kind=ComplianceType.objects.get(code="gas"))
    Certificate.objects.create(requirement=gas, issued_on=TODAY - timedelta(days=300),
                               expires_on=TODAY + timedelta(days=65), reference="GAS-1")
    PlannedTask.objects.create(property=mine, title="Gutter clearance", frequency_months=12,
                               next_due=TODAY + timedelta(days=40))
    return {"sue": sue, "tom": tom, "lease": lease, "case": case, "mine": mine}


def kinds_of(dates):
    return sorted({k.kind for k in dates})


def test_a_persons_key_dates(estate):
    switch(compliance_enabled=True, maintenance_enabled=True)
    sue = estate["sue"]
    mine = keydates.key_dates(sue)
    assert kinds_of(mine) == ["cases", "compliance", "documents", "events", "maintenance"]
    titles = [k.title for k in mine]
    assert "Target date: " + estate["case"].reference + " New shop front" in titles
    assert not any("Depot fence" in t for t in titles)  # Tom's case
    assert any(t.startswith("Gas safety") and "runs out: P1 Shop" in t for t in titles)
    assert any(t == "Gutter clearance: P1 Shop" for t in titles)
    assert any(t.startswith("Document review: L1 ") for t in titles)
    assert [k.on for k in mine] == sorted(k.on for k in mine)
    everyone = keydates.key_dates(sue, include_all=True)
    assert any("Depot fence" in k.title for k in everyone)
    # Modules switched off, or not open to the person, leave their dates out
    switch(compliance_enabled=False, maintenance_enabled=False)
    assert kinds_of(keydates.key_dates(sue)) == ["cases", "documents", "events"]
    # A finished case drops off
    Case.objects.filter(pk=estate["case"].pk).update(decision_on=TODAY)
    assert not any("New shop front" in k.title for k in keydates.key_dates(sue))


def test_the_feed_offers_each_kind(client, estate):
    sue = estate["sue"]
    client.force_login(sue)
    page = client.get(reverse("leases:calendar")).content.decode()
    assert "See key dates in Outlook" in page and 'name="kind_cases"' in page
    feed = CalendarFeed.objects.get(user=sue)
    body = client.get(f"/calendar/{feed.token}.ics").content.decode()
    assert "New shop front" not in body  # an older feed keeps lease events only
    client.post(reverse("leases:calendar"), {"kind_events": "1", "kind_cases": "1", "kind_documents": "1"})
    feed.refresh_from_db()
    assert feed.kinds == ["events", "cases", "documents"]
    body = client.get(f"/calendar/{feed.token}.ics").content.decode().replace("\r\n ", "")
    assert "New shop front" in body and "Document review: L1" in body and "Rent review" in body
    assert f"UID:phaema-case-{estate['case'].pk}@" in body
    assert "UID:phaema-event-" in body  # the same UIDs as before, so calendars do not show duplicates


def test_shared_calendar_is_kept_in_step(estate, m365, calls):
    switch(m365_calendar_enabled=True, compliance_enabled=True, maintenance_enabled=True)
    assert graph.calendar_on()
    done = outlook.sync()
    added = [c for c in calls if c[0] == "POST"]
    assert done["added"] == len(added) == OutlookEntry.objects.count() >= 6
    assert all(c[1] == "/users/estates@council.example/calendar/events" for c in added)
    shop_front = next(c[2] for c in added if "New shop front" in c[2]["subject"])
    assert shop_front["isAllDay"] and shop_front["showAs"] == "free"
    assert "https://phaema.council.example/cases/" in shop_front["body"]["content"]
    # Nothing changed: nothing sent
    calls.clear()
    assert outlook.sync() == {"added": 0, "changed": 0, "removed": 0, "left": 0} and calls == []
    # A new target date changes the entry; a decided case removes it
    Case.objects.filter(pk=estate["case"].pk).update(target_date=TODAY + timedelta(days=30))
    assert outlook.sync()["changed"] == 1 and calls[-1][0] == "PATCH"
    Case.objects.filter(pk=estate["case"].pk).update(decision_on=TODAY)
    assert outlook.sync()["removed"] == 1 and calls[-1][0] == "DELETE"
    assert not OutlookEntry.objects.filter(key=f"case-{estate['case'].pk}").exists()


def test_shared_calendar_spreads_a_big_first_run(estate, m365, calls):
    switch(m365_calendar_enabled=True)
    first = outlook.sync(max_changes=2)
    assert first["added"] == 2 and first["left"] >= 1
    second = outlook.sync()
    assert second["added"] == first["left"] and second["left"] == 0


def test_an_entry_deleted_in_outlook_is_written_again(estate, m365, calls, monkeypatch):
    switch(m365_calendar_enabled=True)
    outlook.sync()
    Case.objects.filter(pk=estate["case"].pk).update(target_date=TODAY + timedelta(days=31))
    real = graph.call

    def gone(method, path, payload=None, doing="", retry=True):
        if method == "PATCH":
            raise graph.GraphError("Microsoft 365 refused to change an entry in the shared calendar (404).")
        return real(method, path, payload, doing, retry)

    monkeypatch.setattr(graph, "call", gone)
    assert outlook.sync()["added"] == 1


# ---------------------------------------------------------------- the check page

def test_check_page_for_administrators_only(client, make_user, m365, calls):
    admin = make_user("ann", "Administrators", email="ann@example.org")
    sue = make_user("sue", "Surveyors")
    client.force_login(sue)
    assert client.get("/settings/microsoft-365/").status_code == 403
    client.force_login(admin)
    page = client.get("/settings/microsoft-365/").content.decode()
    assert "estates@council.example" in page and "Set (not shown)" in page and "secret" not in page.lower().replace(
        "client secret", "")
    client.post("/settings/microsoft-365/", {"test_email": "1"})
    assert calls[0][1] == "/users/estates@council.example/sendMail"
    assert calls[0][2]["message"]["toRecipients"][0]["emailAddress"]["address"] == "ann@example.org"
