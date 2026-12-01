# SPDX-License-Identifier: AGPL-3.0-or-later
import json

from django.core.management.base import BaseCommand

from apps.core import health


class Command(BaseCommand):
    help = ("Check that PHAEMA is working properly: database, hourly housekeeping, disk space, backups, restore "
            "tests, emails and sign-in pauses. Exits with 1 if anything needs fixing.")

    def add_arguments(self, parser):
        parser.add_argument("--alert", action="store_true",
                            help="Email administrators about any problems (at most once a day for the same ones).")
        parser.add_argument("--json", action="store_true", help="Print the results as JSON.")

    def handle(self, *args, **options):
        results = health.run()
        if options["json"]:
            self.stdout.write(json.dumps([r.__dict__ for r in results], indent=2))
        else:
            marks = {health.OK: "OK  ", health.ATTENTION: "NOTE", health.PROBLEM: "FIX "}
            for r in results:
                self.stdout.write(f"{marks[r.status]} {r.name}: {r.message}")
        if options["alert"]:
            sent = health.send_alert(results)
            if sent:
                self.stdout.write(f"Emailed {sent} administrator(s).")
        if health.problems(results):
            raise SystemExit(1)
