# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regular emails to staff, sent by the hourly housekeeping.

One address that cannot be reached must not stop everyone else's email, or the rest of the housekeeping. An address the
mail server refuses is tried again after a day, not every hour. If the mail server itself cannot be used, the rest are
left for the next hour. The health check shows both.
"""
import hashlib
import logging
import re
import smtplib
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import Heartbeat

log = logging.getLogger(__name__)

WAIT = timedelta(hours=24)
REFUSED, DOWN = "email-refused-", "email-down"


class MailServerDown(Exception):
    """No email can be sent at the moment, whoever it is to."""


def _name(address):
    return REFUSED + hashlib.sha256(address.strip().lower().encode()).hexdigest()[:20]  # names hold 40 characters


def _refuses_address(err):
    """True if the mail server refused this address for good, False if only for now, None if the fault is elsewhere."""
    if isinstance(err, smtplib.SMTPRecipientsRefused):
        return all(code >= 500 for code, _text in err.recipients.values())
    if isinstance(err, smtplib.SMTPDataError):  # taken, then refused once the server had read it
        return err.smtp_code >= 500
    if isinstance(err, UnicodeError):  # an address that cannot be written in an email
        return True
    found = re.search(r"\((\d{3})\)", str(err)) if err.__class__.__name__ == "GraphError" else None
    return True if found and found[1] == "400" else None


def waiting(address):
    """The address was refused less than a day ago, so it is not tried again yet."""
    return Heartbeat.objects.filter(name=_name(address), at__gt=timezone.now() - WAIT).exists()


def send(subject, body, address):
    """Send one email. True if it went; False if this address was refused. Raises MailServerDown if none can be sent."""
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [address])
    except Exception as err:  # noqa: BLE001 - mail servers fail in many ways, and none may stop the housekeeping
        refused = _refuses_address(err)
        if refused is None:
            log.exception("The mail server cannot be used")
            Heartbeat.beat(DOWN, err.__class__.__name__)
            raise MailServerDown from err
        log.warning("The mail server refused %s: %s", address, err)
        if refused:
            Heartbeat.beat(_name(address), address)
        return False
    Heartbeat.objects.filter(name__in=(DOWN, _name(address))).delete()
    return True


def refused_addresses():
    """Addresses refused in the last two days: each is tried daily while there is something to send."""
    return sorted(Heartbeat.objects.filter(name__startswith=REFUSED, at__gt=timezone.now() - 2 * WAIT)
                  .values_list("detail", flat=True))


def down():
    """The kind of fault, if the mail server could not be used when last tried in the past day."""
    beat = Heartbeat.last(DOWN)
    return beat.detail if beat and beat.at > timezone.now() - WAIT else ""


def housekeeping():
    Heartbeat.objects.filter(name__startswith="email-", at__lt=timezone.now() - 30 * WAIT).delete()
