# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compare the interfaces other systems use with docs/api-contract.json, and update that file.

    python manage.py api_contract                          what has changed, and whether it breaks anything
    python manage.py api_contract --update                 record changes that break nothing
    python manage.py api_contract --update --breaking "…"  record a breaking change, with the reason
"""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.core import api_contract


class Command(BaseCommand):
    help = "Check the API and other interfaces for changes that would break a connected system (docs/api-changes.md)."

    def add_arguments(self, parser):
        parser.add_argument("--update", action="store_true", help="Write the changes to docs/api-contract.json.")
        parser.add_argument("--breaking", metavar="REASON", default="",
                            help="With --update: accept the breaking changes, and record why.")

    def handle(self, *args, update, breaking, **options):
        reason = breaking.strip()
        if reason and not update:
            raise CommandError("Use --breaking together with --update.")
        agreed, accepted = api_contract.load()
        now = api_contract.build()
        breaks, safe = api_contract.compare(agreed, now)
        for title, found in (("Would break a connected system:", breaks), ("Breaks nothing:", safe)):
            if found:
                self.stdout.write(title)
                for line in found:
                    self.stdout.write(f"  - {line}")
        if now == agreed:
            self.stdout.write("Nothing has changed for connected systems.")
            return
        if not update:
            raise CommandError("docs/api-contract.json is out of date. Read docs/api-changes.md, then use --update.")
        if breaks and not reason:
            raise CommandError("Not updated: there are breaking changes. Keep the old way working beside the new one, "
                               'or accept them with --breaking "the reason".')
        if breaks:
            accepted = [*accepted, {"after release": settings.PHAEMA_VERSION, "reason": reason, "changes": breaks}]
        api_contract.save(now, accepted)
        self.stdout.write("docs/api-contract.json updated. Add the change under API in CHANGELOG.md"
                          + (", and under Before updating." if breaks else "."))
