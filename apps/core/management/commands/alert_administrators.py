# SPDX-License-Identifier: AGPL-3.0-or-later
from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.db import Error

from apps.core import health


class Command(BaseCommand):
    help = "Email administrators a message about this installation (used by './phaema.sh refresh --scheduled')."

    def add_arguments(self, parser):
        parser.add_argument("message")

    def handle(self, *args, **options):
        try:
            recipients = health.alert_recipients()
        except Error:  # the database may be what is wrong
            recipients = sorted(settings.PHAEMA_ALERT_EMAILS)
        if not recipients:
            raise CommandError("There is no one to email: no administrator has an address, and PHAEMA_ALERT_EMAILS "
                               "is not set.")
        send_mail(f"PHAEMA ({settings.PHAEMA_ORGANISATION_NAME}): security update",
                  f"{options['message']}\n\nSite: {settings.PHAEMA_BASE_URL}\n"
                  "The details are in /var/log/phaema-refresh.log on the server.\n", None, recipients)
        self.stdout.write(f"Emailed {len(recipients)} administrator(s).")
