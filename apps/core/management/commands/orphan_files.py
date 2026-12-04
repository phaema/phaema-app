# SPDX-License-Identifier: AGPL-3.0-or-later
"""List, or remove, stored files that no record uses (./phaema.sh orphan-files)."""
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

from apps.core import stored_files as files


def _size(n):
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024


class Command(BaseCommand):
    help = "List stored files that no record uses (older than a day). With --delete, remove them."

    def add_arguments(self, parser):
        parser.add_argument("--delete", action="store_true", help="Remove the files listed. Take a backup first.")
        parser.add_argument("--hours", type=int, default=files.MIN_AGE_HOURS,
                            help="Only files older than this many hours (default 24).")

    def handle(self, *args, **options):
        found = files.orphans(options["hours"])
        total = sum(size for _name, size in found)
        if not found:
            self.stdout.write("No unused files.")
            return
        for name, size in found[:50]:
            self.stdout.write(f"  {name}  ({_size(size)})")
        if len(found) > 50:
            self.stdout.write(f"  ... and {len(found) - 50} more")
        self.stdout.write(f"{len(found)} unused files, {_size(total)} in all.")
        if not options["delete"]:
            self.stdout.write("Nothing was removed. Take a backup, then run again with --delete to remove them.")
            return
        for name, _size_bytes in found:
            default_storage.delete(name)
        self.stdout.write(self.style.SUCCESS(f"Removed {len(found)} files."))
