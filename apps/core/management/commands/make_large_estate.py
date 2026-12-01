# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build a fictional county-sized estate for a performance trial. See apps/core/large_estate.py.

    python manage.py make_large_estate            # a county or unitary council
    python manage.py make_large_estate --scale 0.05

It refuses to run on the public test site (PHAEMA_DEMO_SITE) and on any database that already holds properties,
agreements or cases, so it cannot be run over real or demonstration records by mistake. Use a database made for
the trial, and a MEDIA_ROOT of its own: the placeholder files are written there."""
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Build a fictional county-sized estate in an empty database, for performance trials."

    def add_arguments(self, parser):
        parser.add_argument("--scale", type=float, default=1.0, help="1 is a county or unitary council (default).")
        parser.add_argument("--seed", type=int, default=2026)

    def handle(self, *args, scale, seed, **options):
        from apps.cases.models import Case
        from apps.core.large_estate import Builder
        from apps.leases.models import Lease
        from apps.properties.models import Property

        if settings.PHAEMA_DEMO_SITE:
            raise CommandError("This is the public test site (PHAEMA_DEMO_SITE). Build the large estate in a "
                               "database made for the trial.")
        if Property.objects.exists() or Lease.objects.exists() or Case.objects.exists():
            raise CommandError("This database already holds properties, agreements or cases. The large estate is "
                               "only built in an empty database made for the trial.")
        started = time.monotonic()
        Builder(scale=scale, seed=seed, out=self.stdout.write).build()
        self.stdout.write(self.style.SUCCESS(f"Built in {time.monotonic() - started:.0f} seconds."))
