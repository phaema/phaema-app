# SPDX-License-Identifier: AGPL-3.0-or-later
import logging
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.core.models import Heartbeat, ModuleSettings

log = logging.getLogger(__name__)


def close_accounts():
    from apps.core.outside import close_ended

    return close_ended()


def rents():
    from apps.leases.workflow import sync_all

    return sync_all()


def cases():
    from apps.cases.workflow import auto_open

    return auto_open()


def lease_reminders():
    from apps.leases.reminders import send_reminders

    return send_reminders(base_url=settings.PHAEMA_BASE_URL)


def service_charge_deadlines():
    if not ModuleSettings.load().service_charges_enabled:
        return 0
    from apps.servicecharges.deadlines import send_weekly

    return send_weekly(base_url=settings.PHAEMA_BASE_URL)


def credit_control():
    if not ModuleSettings.load().rent_ledger_enabled:
        return 0
    from apps.ledger.creditcontrol import auto_open_cases

    return auto_open_cases()


def index_figures():
    if not getattr(settings, "PHAEMA_FETCH_INDICES", True):
        return 0
    from apps.leases.indexation import update_all

    return update_all()


def certificate_reminders():
    from apps.portal.reminders import send_certificate_reminders

    return send_certificate_reminders()


def planned_jobs():
    if not ModuleSettings.load().maintenance_enabled:
        return 0
    from apps.maintenance.workflow import auto_raise

    return auto_raise()


def confirmation_reminders():
    from apps.space.department import send_reminders

    return send_reminders(settings.PHAEMA_BASE_URL)


def tidy_up():
    from apps.ai import oauth as ai_oauth
    from apps.ai.models import ToolCall
    from apps.core import staff_email
    from apps.core.models import SecurityEvent
    from apps.portal.models import SignInCode

    SignInCode.purge()
    year_ago = timezone.now() - timedelta(days=365)
    SecurityEvent.objects.filter(at__lt=year_ago).delete()
    ToolCall.objects.filter(at__lt=year_ago).delete()
    ai_oauth.housekeeping()
    staff_email.housekeeping()


TASKS = [
    ("closing accounts whose access has ended", close_accounts), ("stepped rents and lease events", rents),
    ("opening cases", cases), ("lease reminders", lease_reminders),
    ("service charge deadlines", service_charge_deadlines), ("credit control", credit_control),
    ("index figures", index_figures), ("certificate reminders", certificate_reminders),
    ("planned maintenance jobs", planned_jobs), ("yearly confirmation reminders", confirmation_reminders),
    ("tidying up", tidy_up),
]


class Command(BaseCommand):
    help = ("Daily housekeeping: apply stepped rents that take effect today, bring lease events up to date, "
            "and send reminders. Safe to run as often as you like. If one part fails, the others still run.")

    def handle(self, *args, **options):
        done, failed = {}, []
        for name, task in TASKS:
            try:
                done[task] = task() or 0
            except Exception:  # noqa: BLE001 - one part must not stop the others; the health check reports it
                log.exception("Housekeeping: %s failed", name)
                done[task] = 0
                failed.append(name)
        self.calendar()
        Heartbeat.beat("housekeeping", "; ".join(failed))
        emails = sum(done[t] for t in (lease_reminders, service_charge_deadlines, certificate_reminders,
                                       confirmation_reminders))
        self.stdout.write(f"Rents updated: {done[rents]}. Cases opened: {done[cases]}. Planned jobs raised: "
                          f"{done[planned_jobs]}. Reminder emails sent: {emails}. Accounts closed (access ended): "
                          f"{done[close_accounts]}. Index figures added: {done[index_figures]}. Arrears cases opened "
                          f"by credit control: {done[credit_control]}.")
        if failed:
            raise CommandError(f"These parts failed (the reasons are above): {'; '.join(failed)}.")

    def calendar(self):
        """Its faults are shown on the Microsoft 365 page, and do not count as failed housekeeping."""
        from apps.connectors import graph

        try:
            if graph.calendar_on():
                from apps.connectors.outlook import sync

                self.stdout.write(f"Shared Outlook calendar: {sync()}.")
        except graph.GraphError as err:  # logged by graph
            self.stderr.write(f"Shared Outlook calendar not updated: {err}")
        except Exception:  # noqa: BLE001
            log.exception("Shared Outlook calendar not updated")
            self.stderr.write("Shared Outlook calendar not updated.")
