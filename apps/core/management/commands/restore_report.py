# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check a backup that has been restored into a separate database (./phaema.sh restore-test does this).

Compares the restored database with the live one, table by table, checks the change log's lock came back, and,
given the list of files in the matching files backup, that every document and photo the restored records point at
is in it. The live database is only read.
"""
import time

from django.apps import apps
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, models

ALIAS = "restored"


def _tables(alias):
    with connections[alias].cursor() as cursor:
        # spatial_ref_sys is PostGIS's own reference list, the same in every database.
        cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename <> 'spatial_ref_sys' "
                       "ORDER BY tablename")
        names = [row[0] for row in cursor.fetchall()]
        counts = {}
        for name in names:
            cursor.execute(f'SELECT count(*) FROM "{name}"')  # noqa: S608 - names come from pg_tables
            counts[name] = cursor.fetchone()[0]
    return counts


def _migrations(alias):
    with connections[alias].cursor() as cursor:
        cursor.execute("SELECT app, name FROM django_migrations")
        return {tuple(row) for row in cursor.fetchall()}


def _audit_locked(alias):
    with connections[alias].cursor() as cursor:
        cursor.execute("SELECT count(*) FROM pg_trigger WHERE tgname IN "
                       "('phaema_audit_no_change', 'phaema_audit_no_truncate')")
        return cursor.fetchone()[0] == 2


def _files(alias):
    """Every file path stored on a record in the restored database."""
    paths = set()
    for model in apps.get_models():
        fields = [f.name for f in model._meta.concrete_fields if isinstance(f, models.FileField)]
        if not fields or model._meta.proxy:
            continue
        for row in model._default_manager.using(alias).values_list(*fields):
            paths.update(p for p in row if p)
    return paths


class Command(BaseCommand):
    help = "Check a backup restored into a separate database against the live one. Exits with 1 if it fails."

    def add_arguments(self, parser):
        parser.add_argument("--database", required=True, help="The database the backup was restored into.")
        parser.add_argument("--media-list", help="A file listing the paths in the files backup (tar -tzf output).")
        parser.add_argument("--seconds", type=int, help="How long the restore took, to put in the record.")
        parser.add_argument("--record", action="store_true", help="Record the test for the health check.")

    def handle(self, *args, **options):
        started = time.monotonic()
        live_settings = connections.databases["default"]
        if options["database"] == live_settings["NAME"]:
            raise CommandError("Give the name of the separate database the backup was restored into, not the live one.")
        connections.databases[ALIAS] = {**live_settings, "NAME": options["database"]}
        failures, notes = [], []
        try:
            restored = _tables(ALIAS)
            live = _tables("default")
            missing = sorted(set(live) - set(restored))
            if missing:
                failures.append(f"{len(missing)} table(s) missing from the backup: {', '.join(missing[:10])}")
            rows = sum(restored.values())
            if not rows:
                failures.append("The restored database is empty.")
            newer = _migrations("default") - _migrations(ALIAS)
            if newer:
                notes.append(f"The live database has {len(newer)} newer migration(s) than the backup (an update "
                             "since the backup was made); './phaema.sh restore' then 'migrate' would apply them.")
            if not _audit_locked(ALIAS):
                failures.append("The change log's lock (database triggers) did not come back with the backup.")
            missing_files = 0
            if options["media_list"]:
                with open(options["media_list"], encoding="utf-8") as fh:
                    listed = {line.strip().removeprefix("./").removeprefix("media/") for line in fh if line.strip()}
                stored = _files(ALIAS)
                missing_files = len(stored - listed)
                if missing_files:
                    failures.append(f"{missing_files} of {len(stored)} document and photo file(s) the records point "
                                    "at are not in the files backup.")
                else:
                    notes.append(f"All {len(stored)} document and photo file(s) are in the files backup.")
            else:
                notes.append("No files backup was checked.")
        finally:
            connections[ALIAS].close()
            del connections.databases[ALIAS]

        seconds = options["seconds"]
        took = f" in {seconds // 60} min {seconds % 60} s" if seconds is not None else ""
        self.stdout.write(f"Restored {len(restored)} tables and {rows:,} rows{took}.")
        compared = sorted(set(live) & set(restored), key=lambda t: -live[t])[:8]
        for table in compared:
            self.stdout.write(f"  {table}: {restored[table]:,} in the backup, {live[table]:,} live")
        for note in notes:
            self.stdout.write(f"Note: {note}")
        for failure in failures:
            self.stderr.write(f"FAILED: {failure}")
        verdict = "passed" if not failures else "failed"
        self.stdout.write(f"Restore test {verdict} (checked in {time.monotonic() - started:.0f} s).")
        if options["record"] and not failures:
            from apps.core.models import Heartbeat

            Heartbeat.beat("restore-test", f"{len(restored)} tables, {rows:,} rows{took}, passed.")
        if failures:
            raise SystemExit(1)
