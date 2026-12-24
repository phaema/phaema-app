# SPDX-License-Identifier: AGPL-3.0-or-later
"""Get a copy of the demonstration data ready for training/capture.py.

    DATABASE_URL=... python manage.py load_demo_data --reset
    DATABASE_URL=... python training/prepare.py

Makes the trainer's account (Tess Trainer, a superuser with every access area; for a copy used only for pictures, never
a live or public site), switches on emailing demands, has the scanned documents read and runs a trial import."""
import io
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "phaema.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.contrib.auth.models import Group  # noqa: E402
from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402
from django.core.management import call_command  # noqa: E402

LEASES = [  # tenant, premises, rent: invented, and never saved
    ("Mill Lane Ceramics Ltd", "DM-N01-U04", 18500), ("Harbour Print Ltd", "DM-N01-U10", 14200),
    ("Fern and Oak Joinery", "DM-W01-U04", 21750), ("Tidewell Cycles Ltd", "DM-W01-U10", 9400),
    ("Copper Kettle Catering Ltd", "DM-K01-U04", 23600), ("Bright Lane Studios", "DM-K01-U10", 13400),
]


def trainer():
    from apps.core.models import AccessArea

    user, _new = get_user_model().objects.get_or_create(username="demo.trainer")
    user.first_name, user.last_name, user.email = "Tess", "Trainer", "trainer@example.org"
    user.is_staff = user.is_superuser = user.is_active = True
    user.set_unusable_password()
    user.save()
    user.groups.set([Group.objects.get(name="Administrators")])
    user.access_areas.set(AccessArea.objects.all())
    return user


def trial_import(user):
    from openpyxl import Workbook

    from apps.imports import migration
    from apps.imports.sheets import LeaseSheet, PartySheet

    book = Workbook()
    parties, leases = book.active, book.create_sheet("Leases")
    parties.title = "Parties"
    heading = {(s, c.field): c.heading for s in (PartySheet, LeaseSheet) for c in s.columns}
    parties.append([heading[PartySheet, "name"], heading[PartySheet, "party_type"]])
    leases.append([heading[LeaseSheet, f] for f in (
        "reference", "counterparty", "properties", "agreement_type", "term_start", "term_end", "annual_rent")])
    for i, (tenant, premises, rent) in enumerate(LEASES, 1):
        parties.append([tenant, "Company"])
        leases.append([f"OLD-{i:03d}", tenant, premises, "Lease", "29/09/2026", "28/09/2031", rent])
    out = io.BytesIO()
    book.save(out)
    adapter = next(a for a in migration.adapters_for(user) if a.key == "leases")
    upload = SimpleUploadedFile("leases-from-old-system.xlsx", out.getvalue())
    total = sum(rent for *_rest, rent in LEASES)
    migration.run(adapter, upload, "trial", user, {"Leases:annual_rent": total, "Leases:rows": len(LEASES)})


def main():
    from apps.core.models import ModuleSettings

    user = trainer()
    ModuleSettings.load()
    ModuleSettings.objects.update(email_demands=True)
    call_command("ocr_scans", backlog=True, limit=1000)
    trial_import(user)
    print("Ready for training/capture.py.")


if __name__ == "__main__":
    main()
