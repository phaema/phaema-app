# SPDX-License-Identifier: AGPL-3.0-or-later
"""One address or one part that fails must not stop the hourly housekeeping."""
import smtplib
from datetime import date, timedelta

import pytest
from django.core import mail
from django.core.mail.backends.locmem import EmailBackend as Memory
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.connectors.graph import GraphError
from apps.core import health, staff_email
from apps.core.models import Heartbeat
from apps.leases.models import Lease, LeaseEvent, Party, ReminderLog
from apps.leases.reminders import send_reminders

pytestmark = pytest.mark.django_db
FAULTS = {}


class Server(Memory):
    """A mail server that fails for the addresses in FAULTS ("*" for all of them)."""

    def send_messages(self, messages):
        for message in messages:
            fault = FAULTS.get("*") or FAULTS.get(message.to[0])
            if fault:
                raise fault
        return super().send_messages(messages)


@pytest.fixture(autouse=True)
def server(settings):
    FAULTS.clear()
    settings.EMAIL_BACKEND = f"{__name__}.Server"
    settings.PHAEMA_FETCH_INDICES = False


def refused(address, code=556):
    return smtplib.SMTPRecipientsRefused({address: (code, b"domain does not accept mail")})


@pytest.fixture
def two_people(make_user):
    party = Party.objects.create(name="Tenant")
    lease = Lease.objects.create(reference="L1", counterparty=party, direction="out", status="current",
                                 term_start=date(2020, 1, 1))
    LeaseEvent.objects.filter(lease=lease).delete()
    people = [make_user(n, "Surveyors", email=f"{n}@council.gov.uk") for n in ("ann", "bob")]
    for person in people:
        LeaseEvent.objects.create(lease=lease, event_type="review", due_date=date.today() + timedelta(days=5),
                                  assigned_to=person)
    return people


def _to():
    return sorted(m.to[0] for m in mail.outbox)


def _emails():
    return next(r for r in health.run() if r.name == "emails")


def test_a_refused_address_does_not_stop_the_others_and_waits_a_day(two_people):
    FAULTS["ann@council.gov.uk"] = refused("ann@council.gov.uk")
    assert send_reminders() == 1
    assert _to() == ["bob@council.gov.uk"]
    assert not ReminderLog.objects.filter(sent_to="ann@council.gov.uk").exists()  # not recorded as sent
    assert _emails().status == health.ATTENTION and "ann@council.gov.uk" in _emails().message

    FAULTS.clear()
    assert send_reminders() == 0  # not tried again yet
    Heartbeat.objects.filter(name__startswith="email-refused").update(at=timezone.now() - timedelta(hours=25))
    assert send_reminders() == 1
    assert _to() == ["ann@council.gov.uk", "bob@council.gov.uk"]
    assert _emails().status == health.OK


def test_a_corrected_address_is_used_at_once(two_people):
    FAULTS["ann@council.gov.uk"] = refused("ann@council.gov.uk")
    send_reminders()
    two_people[0].email = "anne@council.gov.uk"
    two_people[0].save()
    assert send_reminders() == 1
    assert "anne@council.gov.uk" in _to()


def test_a_server_that_is_down_is_tried_again_next_time(two_people):
    FAULTS["*"] = ConnectionRefusedError()
    assert send_reminders() == 0
    assert ReminderLog.objects.count() == 0
    assert _emails().status == health.PROBLEM and "ConnectionRefusedError" in _emails().message
    FAULTS.clear()
    assert send_reminders() == 2
    assert _emails().status == health.OK


@pytest.mark.parametrize("fault, answer", [
    (refused("a@b.uk"), True), (refused("a@b.uk", 450), False), (smtplib.SMTPDataError(554, b"no"), True),
    (smtplib.SMTPAuthenticationError(535, b"no"), None), (TimeoutError(), None),
    (GraphError("Microsoft 365 refused to send an email (400). Bad address"), True),
    (GraphError("Microsoft 365 refused to sign in (401)."), None)])
def test_an_address_and_a_server_are_told_apart(fault, answer):
    assert staff_email._refuses_address(fault) is answer


def test_service_charge_deadlines_go_once_each_monday(make_user, monkeypatch):
    from apps.servicecharges import deadlines

    monkeypatch.setattr(deadlines, "upcoming", lambda today: ["one"])
    monkeypatch.setattr(deadlines, "render_to_string", lambda *a: "text")
    make_user("ann", "Administrators", email="ann@council.gov.uk")
    make_user("bob", "Administrators", email="bob@council.gov.uk")
    FAULTS["ann@council.gov.uk"] = refused("ann@council.gov.uk")
    monday = date(2026, 12, 28)
    assert [deadlines.send_weekly(monday) for _hour in range(3)] == [1, 0, 0]
    assert deadlines.send_weekly(monday + timedelta(days=7)) == 1


def test_one_part_failing_leaves_the_rest_running(monkeypatch):
    def broken():
        raise RuntimeError("broken")

    monkeypatch.setattr("apps.cases.workflow.auto_open", broken)
    called = []
    monkeypatch.setattr("apps.ai.oauth.housekeeping", lambda: called.append(1))
    with pytest.raises(CommandError, match="opening cases"):
        call_command("daily_tasks")
    assert called  # the last part still ran
    result = health.check_housekeeping()
    assert result.status == health.PROBLEM and "opening cases" in result.message
    monkeypatch.undo()
    call_command("daily_tasks")
    assert health.check_housekeeping().status == health.OK


def test_a_test_site_does_not_email_made_up_people(settings):
    from django.core.mail import EmailMessage

    settings.EMAIL_BACKEND = "apps.connectors.mail.EmailBackend"
    settings.PHAEMA_FALLBACK_EMAIL_BACKEND = f"{__name__}.Server"
    settings.PHAEMA_DEMO_SITE = True
    FAULTS["demo.fkhan@example.org"] = refused("demo.fkhan@example.org")
    assert EmailMessage("a", "b", None, ["demo.fkhan@example.org"]).send() == 1
    assert EmailMessage("a", "b", None, ["real@council.gov.uk"]).send() == 1
    assert _to() == ["real@council.gov.uk"]
    settings.PHAEMA_DEMO_SITE = False
    with pytest.raises(smtplib.SMTPRecipientsRefused):
        EmailMessage("a", "b", None, ["demo.fkhan@example.org"]).send()


def test_yearly_confirmations_reach_the_others_once_when_an_address_is_refused(monkeypatch, make_user, settings):
    from types import SimpleNamespace

    from apps.core.models import ModuleSettings
    from apps.space import department

    modules = ModuleSettings.load()
    modules.space_enabled = True
    modules.save()
    ann, bob = (make_user(n, "Surveyors", email=f"{n}@council.gov.uk") for n in ("ann", "bob"))
    monkeypatch.setattr(department, "confirmation_rows", lambda **kw: [
        SimpleNamespace(confirmation=None, occupier=SimpleNamespace(liaison=p, name="Housing"),
                        building=SimpleNamespace(name="Civic Centre")) for p in (ann, bob)])
    FAULTS["ann@council.gov.uk"] = refused("ann@council.gov.uk")
    assert [department.send_reminders("https://x.uk") for _hour in range(3)] == [1, 0, 0]
    FAULTS.clear()
    Heartbeat.objects.filter(name__startswith="email-refused").update(at=timezone.now() - timedelta(hours=25))
    assert [department.send_reminders("https://x.uk") for _hour in range(3)] == [1, 0, 0]
    assert _to() == ["ann@council.gov.uk", "bob@council.gov.uk"]
