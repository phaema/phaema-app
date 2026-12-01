# SPDX-License-Identifier: AGPL-3.0-or-later
from django.core.management.base import BaseCommand

from apps.core.models import Heartbeat


class Command(BaseCommand):
    help = "Record that a backup has just been made (./phaema.sh backup runs this), for the health check."

    def add_arguments(self, parser):
        parser.add_argument("name", nargs="?", default="", help="The backup's file name.")

    def handle(self, *args, **options):
        Heartbeat.beat("backup", options["name"])
