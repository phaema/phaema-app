# SPDX-License-Identifier: AGPL-3.0-or-later
"""Is PHAEMA working properly? Checks the database, the hourly housekeeping, free disk space, backups, restore tests,
emails that did not go, paused sign-ins and how old the parts under PHAEMA are.

`python manage.py check_health` prints the results; with `--alert` (run every hour by the server installer's cron
job) it emails administrators when something needs fixing. `/health/` stays a bare "is it up" answer for the
container; `/health/full/` gives the result of each check, without details, to a monitoring service that sends the
token set in PHAEMA_HEALTH_TOKEN.
"""
import hashlib
import shutil
from dataclasses import dataclass
from datetime import date, timedelta

from django.conf import settings
from django.db import connection
from django.utils import timezone

PROBLEM = "problem"  # something is wrong: administrators are emailed
ATTENTION = "attention"  # worth knowing, not urgent: shown but not emailed
OK = "ok"

HOUSEKEEPING_HOURS = 3  # the scheduler runs it every hour
BACKUP_HOURS = 26  # daily backups at 02:30
RESTORE_TEST_DAYS = 92  # a quarterly restore test
ALERT_REPEAT_HOURS = 24
REFRESH_DAYS = 45  # './phaema.sh refresh' runs every month


@dataclass
class Result:
    name: str
    status: str
    message: str


def _ago(when):
    delta = timezone.now() - when
    hours = int(delta.total_seconds() // 3600)
    if hours < 1:
        return "less than an hour ago"
    if hours < 48:
        return f"{hours} hours ago"
    return f"{delta.days} days ago"


def check_database():
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return Result("database", OK, "The database answers.")
    except Exception as err:  # noqa: BLE001 - any failure is the answer
        return Result("database", PROBLEM, f"The database does not answer: {err.__class__.__name__}.")


def check_housekeeping():
    from .models import Heartbeat

    beat = Heartbeat.last("housekeeping")
    if beat is None:
        return Result("housekeeping", PROBLEM, "The hourly housekeeping (reminders, rent steps, planned jobs) has "
                                               "never finished. Check that the scheduler is running.")
    if timezone.now() - beat.at > timedelta(hours=HOUSEKEEPING_HOURS):
        return Result("housekeeping", PROBLEM, f"The hourly housekeeping last finished {_ago(beat.at)}. Check that "
                                               "the scheduler is running ('./phaema.sh status' and 'logs').")
    if beat.detail:
        return Result("housekeeping", PROBLEM, f"The hourly housekeeping ran {_ago(beat.at)}, but part of it failed: "
                                               f"{beat.detail}. The reason is in './phaema.sh logs'.")
    return Result("housekeeping", OK, f"The hourly housekeeping last finished {_ago(beat.at)}.")


def check_disk():
    try:
        usage = shutil.disk_usage(settings.MEDIA_ROOT)
    except OSError as err:
        return Result("disk", PROBLEM, f"Cannot read the free space where documents are kept: {err}.")
    free_gb = usage.free / 1024 ** 3
    share = usage.free / usage.total if usage.total else 0
    minimum = settings.PHAEMA_HEALTH_MIN_FREE_GB
    text = f"{free_gb:.1f} GB free ({share:.0%}) where documents are kept."
    if free_gb < minimum or share < 0.10:
        return Result("disk", PROBLEM, f"Disk nearly full: {text} Free some space or add more.")
    return Result("disk", OK, text)


def check_backup():
    from .models import Heartbeat

    beat = Heartbeat.last("backup")
    if beat is None:
        return Result("backup", PROBLEM, "No backup has been recorded. Backups are made by './phaema.sh backup' "
                                         "(the server installer runs it every night).")
    if timezone.now() - beat.at > timedelta(hours=BACKUP_HOURS):
        return Result("backup", PROBLEM, f"The last backup was {_ago(beat.at)}. Check the backup job.")
    return Result("backup", OK, f"The last backup was {_ago(beat.at)}.")


def check_restore_test():
    from .models import Heartbeat

    beat = Heartbeat.last("restore-test")
    if beat is None:
        return Result("restore test", ATTENTION, "No restore test recorded. Run './phaema.sh restore-test' with a "
                                                 "recent backup at least every three months.")
    if timezone.now() - beat.at > timedelta(days=RESTORE_TEST_DAYS):
        return Result("restore test", ATTENTION, f"The last restore test was {_ago(beat.at)}. Run "
                                                 "'./phaema.sh restore-test' with a recent backup.")
    return Result("restore test", OK, f"The last restore test was {_ago(beat.at)}: {beat.detail}")


def check_emails():
    from . import staff_email
    from .models import OutgoingEmail

    since = timezone.now() - timedelta(hours=24)
    failed = OutgoingEmail.objects.filter(status=OutgoingEmail.Status.FAILED, created_at__gte=since).count()
    if failed:
        return Result("emails", PROBLEM, f"{failed} email(s) to tenants were refused in the last 24 hours. See "
                                         "Administration, Emails to tenants.")
    fault = staff_email.down()
    if fault:
        return Result("emails", PROBLEM, f"The mail server cannot be used, so reminders are not being sent ({fault}). "
                                         "Check the email settings; the reason is in './phaema.sh logs'.")
    refused = staff_email.refused_addresses()
    if refused:
        shown = ", ".join(refused[:10]) + (" and others" if len(refused) > 10 else "")
        return Result("emails", ATTENTION, f"The mail server refuses these staff addresses, so their reminders do not "
                                           f"arrive: {shown}. Correct them in Administration, Users.")
    return Result("emails", OK, "No emails refused in the last 24 hours.")


def check_sign_ins():
    from .models import SecurityEvent

    since = timezone.now() - timedelta(hours=24)
    paused = SecurityEvent.objects.filter(kind=SecurityEvent.Kind.PAUSED, at__gte=since)
    count = paused.count()
    if count:
        accounts = sorted({e.username for e in paused[:50] if e.username})
        shown = ", ".join(accounts[:10]) + (" and others" if len(accounts) > 10 else "")
        return Result("sign-ins", PROBLEM, f"Sign-in was paused {count} time(s) in the last 24 hours after repeated "
                                           f"wrong passwords or codes (accounts tried: {shown or 'none given'}). See Manage "
                                           "data, Security events.")
    return Result("sign-ins", OK, "No sign-in pauses in the last 24 hours.")


def check_security_updates():
    """How long since the parts under PHAEMA (Python, Django, system packages) got their security updates."""
    fetched = settings.PHAEMA_PARTS_FETCHED
    if not fetched:
        return Result("security-updates", OK, "Not known here: PHAEMA was not started with './phaema.sh'.")
    days = (timezone.now().date() - date.fromisoformat(fetched)).days
    if days > REFRESH_DAYS:
        return Result("security-updates", ATTENTION, f"The parts under PHAEMA last got security updates {days} days "
                                                     "ago. Run './phaema.sh refresh'.")
    return Result("security-updates", OK, f"The parts under PHAEMA got security updates on {fetched}.")


CHECKS = [check_database, check_housekeeping, check_disk, check_backup, check_restore_test, check_emails,
          check_sign_ins, check_security_updates]


def run():
    results = []
    for check in CHECKS:
        try:
            results.append(check())
        except Exception as err:  # noqa: BLE001 - one broken check must not hide the others
            results.append(Result(check.__name__.removeprefix("check_"), PROBLEM,
                                  f"The check itself failed: {err.__class__.__name__}."))
    return results


def problems(results):
    return [r for r in results if r.status == PROBLEM]


def alert_recipients():
    from django.contrib.auth import get_user_model
    from django.db.models import Q

    User = get_user_model()
    emails = set(User.objects.filter(is_active=True).filter(Q(is_superuser=True) | Q(groups__name="Administrators"))
                 .exclude(email="").values_list("email", flat=True))
    emails.update(settings.PHAEMA_ALERT_EMAILS)
    return sorted(emails)


def send_alert(results):
    """Email administrators about the problems, at most once a day unless the problems change.
    Returns the number of people emailed (0 when nothing was sent)."""
    from django.core.mail import send_mail

    from .models import Heartbeat

    found = problems(results)
    if not found:
        return 0
    fingerprint = hashlib.sha256("|".join(sorted(r.name for r in found)).encode()).hexdigest()[:16]
    last = Heartbeat.last("health-alert")
    if last and last.detail == fingerprint and timezone.now() - last.at < timedelta(hours=ALERT_REPEAT_HOURS):
        return 0
    recipients = alert_recipients()
    if not recipients:
        return 0
    org = getattr(settings, "PHAEMA_ORGANISATION_NAME", "PHAEMA")
    lines = [f"PHAEMA at {settings.PHAEMA_BASE_URL} needs attention:", ""]
    lines += [f"- {r.name}: {r.message}" for r in found]
    lines += ["", "This check runs every hour. You will be emailed again in 24 hours if the problems remain, or "
                  "sooner if they change. Run './phaema.sh health' on the server for the full list."]
    send_mail(f"PHAEMA ({org}): {len(found)} problem(s) to look at", "\n".join(lines), None, recipients)
    Heartbeat.beat("health-alert", fingerprint)
    return len(recipients)
