# SPDX-License-Identifier: AGPL-3.0-or-later
"""Operational assurance: sign-in pauses recorded and logged, live-settings checks, the health check and its
alerts, the monitoring endpoint, and the restore test's comparisons."""
import logging
from datetime import timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from apps.core import checks, health
from apps.core.models import Heartbeat, OutgoingEmail, SecurityEvent
from apps.core.roles import ADMINISTRATORS, SURVEYORS

pytestmark = pytest.mark.django_db


def _login(client, username, password):
    return client.post("/login/", {"username": username, "password": password})


# Sign-in pauses (A01) ---------------------------------------------------------------------------------------------

def test_a_pause_is_recorded_once_and_logged(client, make_user, settings, caplog):
    settings.PHAEMA_SIGNIN_MAX_PER_ACCOUNT = 3
    make_user("pat", SURVEYORS)
    with caplog.at_level(logging.INFO, logger="phaema.security"):
        for _ in range(5):
            _login(client, "pat", "wrong")
    events = SecurityEvent.objects.all()
    assert events.count() == 1  # the failure that reached the limit, not every one after it
    assert events[0].username == "pat" and events[0].kind == SecurityEvent.Kind.PAUSED
    messages = [r.getMessage() for r in caplog.records if r.name == "phaema.security"]
    assert any("Wrong password" in m for m in messages)
    assert any("Sign-in paused" in m for m in messages)
    assert any("refused while paused" in m for m in messages)


def test_wrong_passwords_below_the_limit_record_no_event(client, make_user, settings):
    settings.PHAEMA_SIGNIN_MAX_PER_ACCOUNT = 5
    make_user("pat", SURVEYORS)
    for _ in range(4):
        _login(client, "pat", "wrong")
    assert not SecurityEvent.objects.exists()


def test_security_events_are_for_administrators_only(client, make_user):
    SecurityEvent.objects.create(kind=SecurityEvent.Kind.PAUSED, username="pat", address="10.0.0.1")
    client.force_login(make_user("sam", SURVEYORS))
    assert client.get("/admin/core/securityevent/").status_code == 403
    client.force_login(make_user("ann", ADMINISTRATORS))
    response = client.get("/admin/core/securityevent/")
    assert response.status_code == 200 and "10.0.0.1" in response.content.decode()


# Live settings (A03) ----------------------------------------------------------------------------------------------

def _ids():
    return {m.id for m in checks.live_settings(None)}


def _password(monkeypatch, value):
    from django.conf import settings as live

    monkeypatch.setitem(live.DATABASES["default"], "PASSWORD", value)  # restored after the test


def _live(settings, monkeypatch):
    settings.DEBUG = False
    settings.PHAEMA_BASE_URL = "https://phaema.example.gov.uk"
    settings.SESSION_COOKIE_SECURE = settings.CSRF_COOKIE_SECURE = True
    settings.PHAEMA_BEHIND_HTTPS_PROXY = True
    settings.EMAIL_HOST = "smtp.example.gov.uk"
    settings.ALLOWED_HOSTS = ["phaema.example.gov.uk"]
    settings.PHAEMA_PORTAL_SHOW_CODES = False
    _password(monkeypatch, "x" * 32)


def test_a_properly_set_up_live_site_passes(settings, monkeypatch):
    _live(settings, monkeypatch)
    assert _ids() == set()


def test_development_settings_stop_a_live_site(settings, monkeypatch):
    _live(settings, monkeypatch)
    _password(monkeypatch, "phaema-local")
    settings.SESSION_COOKIE_SECURE = False
    settings.PHAEMA_PORTAL_SHOW_CODES = True
    settings.ALLOWED_HOSTS = ["*"]
    settings.PHAEMA_BEHIND_HTTPS_PROXY = False
    settings.EMAIL_HOST = ""
    settings.PHAEMA_M365_CLIENT_ID = ""
    assert _ids() == {"phaema.E001", "phaema.E002", "phaema.E003", "phaema.W001", "phaema.W002",
                              "phaema.W003"}


def test_a_laptop_and_a_test_site_are_not_held_to_live_rules(settings, monkeypatch):
    _live(settings, monkeypatch)
    settings.PHAEMA_BASE_URL = "http://localhost:8000"
    _password(monkeypatch, "phaema-local")
    assert _ids() == set()
    settings.PHAEMA_PORTAL_SHOW_CODES = True
    settings.PHAEMA_DEMO_SITE = True
    assert _ids() == set()
    settings.DEBUG = True
    settings.PHAEMA_DEMO_SITE = False
    assert _ids() == set()


# Health check (A08) -----------------------------------------------------------------------------------------------

def _healthy(tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    settings.PHAEMA_HEALTH_MIN_FREE_GB = 0
    Heartbeat.beat("housekeeping")
    Heartbeat.beat("backup", "phaema-20261201-023000.sql.gz")
    Heartbeat.beat("restore-test", "passed")


def _statuses():
    return {r.name: r.status for r in health.run()}


def test_all_well(tmp_path, settings):
    _healthy(tmp_path, settings)
    assert set(_statuses().values()) == {health.OK}


def test_stale_housekeeping_and_backup_are_problems(tmp_path, settings):
    _healthy(tmp_path, settings)
    Heartbeat.objects.filter(name="housekeeping").update(at=timezone.now() - timedelta(hours=4))
    Heartbeat.objects.filter(name="backup").delete()
    Heartbeat.objects.filter(name="restore-test").update(at=timezone.now() - timedelta(days=100))
    found = _statuses()
    assert found["housekeeping"] == found["backup"] == health.PROBLEM
    assert found["restore test"] == health.ATTENTION  # shown, not emailed


def test_disk_failed_emails_and_pauses_are_problems(tmp_path, settings):
    _healthy(tmp_path, settings)
    settings.PHAEMA_HEALTH_MIN_FREE_GB = 10 ** 6
    OutgoingEmail.objects.create(kind="demand", to="t@example.com", subject="s", body="b",
                                 status=OutgoingEmail.Status.FAILED)
    SecurityEvent.objects.create(kind=SecurityEvent.Kind.PAUSED, username="pat")
    found = _statuses()
    assert found["disk"] == found["emails"] == found["sign-ins"] == health.PROBLEM


def test_housekeeping_records_its_heartbeat_and_purges_old_events(settings):
    settings.PHAEMA_FETCH_INDICES = False
    old = SecurityEvent.objects.create(kind=SecurityEvent.Kind.PAUSED, username="old")
    SecurityEvent.objects.filter(pk=old.pk).update(at=timezone.now() - timedelta(days=400))
    call_command("daily_tasks")
    assert Heartbeat.last("housekeeping") is not None
    assert not SecurityEvent.objects.filter(pk=old.pk).exists()


def test_record_backup_command():
    call_command("record_backup", "phaema-20261201.sql.gz")
    assert Heartbeat.last("backup").detail == "phaema-20261201.sql.gz"


def test_alerts_go_to_administrators_once_a_day_unless_problems_change(tmp_path, settings, make_user):
    _healthy(tmp_path, settings)
    make_user("ann", ADMINISTRATORS).__class__.objects.filter(username="ann").update(email="ann@council.gov.uk")
    settings.PHAEMA_ALERT_EMAILS = ["it-desk@council.gov.uk"]
    Heartbeat.objects.filter(name="backup").delete()
    assert health.send_alert(health.run()) == 2
    assert sorted(mail.outbox[0].to) == ["ann@council.gov.uk", "it-desk@council.gov.uk"]
    assert "backup" in mail.outbox[0].body
    assert health.send_alert(health.run()) == 0  # the same problem, within the day
    SecurityEvent.objects.create(kind=SecurityEvent.Kind.PAUSED, username="pat")
    assert health.send_alert(health.run()) == 2  # a new problem
    assert len(mail.outbox) == 2


def test_no_alert_when_all_is_well(tmp_path, settings, make_user):
    _healthy(tmp_path, settings)
    make_user("ann", ADMINISTRATORS)
    assert health.send_alert(health.run()) == 0 and not mail.outbox


def test_check_health_command_exit_code(tmp_path, settings):
    _healthy(tmp_path, settings)
    call_command("check_health")
    Heartbeat.objects.filter(name="backup").delete()
    with pytest.raises(SystemExit) as stop:
        call_command("check_health", "--json")
    assert stop.value.code == 1


def test_full_health_needs_the_token(client, tmp_path, settings):
    _healthy(tmp_path, settings)
    settings.PHAEMA_HEALTH_TOKEN = ""
    assert client.get("/health/full/").status_code == 404
    settings.PHAEMA_HEALTH_TOKEN = "s3cret-token"
    assert client.get("/health/full/", HTTP_AUTHORIZATION="Bearer wrong").status_code == 404
    response = client.get("/health/full/", HTTP_AUTHORIZATION="Bearer s3cret-token")
    assert response.status_code == 200 and response.json()["status"] == "ok"
    SecurityEvent.objects.create(kind=SecurityEvent.Kind.PAUSED, username="pat")
    response = client.get("/health/full/", HTTP_AUTHORIZATION="Bearer s3cret-token")
    assert response.status_code == 503
    assert response.json()["checks"]["sign-ins"] == "problem"
    assert "pat" not in response.content.decode()  # results only, never the details


# Restore test (A04) -----------------------------------------------------------------------------------------------

def test_restore_report_compares_tables_files_and_the_audit_lock():
    from apps.core.management.commands import restore_report as rr

    tables = rr._tables("default")
    assert "core_auditentry" in tables and "django_migrations" in tables
    assert rr._audit_locked("default")
    assert isinstance(rr._files("default"), set)


def test_restore_report_refuses_the_live_database(settings):
    from django.core.management.base import CommandError

    with pytest.raises(CommandError):
        call_command("restore_report", "--database", settings.DATABASES["default"]["NAME"])


def test_old_parts_are_noted(settings):
    settings.PHAEMA_PARTS_FETCHED = ""
    assert health.check_security_updates().status == health.OK
    settings.PHAEMA_PARTS_FETCHED = timezone.now().date().isoformat()
    assert health.check_security_updates().status == health.OK
    settings.PHAEMA_PARTS_FETCHED = (timezone.now().date() - timedelta(days=60)).isoformat()
    result = health.check_security_updates()
    assert result.status == health.ATTENTION and "60 days ago" in result.message  # shown, not emailed


def test_a_failed_refresh_is_emailed_even_without_the_database(db, settings, monkeypatch):
    from django.core.management import CommandError, call_command
    from django.db import OperationalError

    settings.PHAEMA_ALERT_EMAILS = ["it@council.example"]
    call_command("alert_administrators", "It was undone.")
    assert "It was undone." in mail.outbox[-1].body

    def no_database():
        raise OperationalError

    monkeypatch.setattr(health, "alert_recipients", no_database)
    call_command("alert_administrators", "PHAEMA is not running.")
    assert mail.outbox[-1].to == ["it@council.example"]
    settings.PHAEMA_ALERT_EMAILS = []
    with pytest.raises(CommandError):
        call_command("alert_administrators", "x")
