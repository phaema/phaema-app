# SPDX-License-Identifier: AGPL-3.0-or-later
from django.db import migrations


def stop_sharing(apps, schema_editor):
    """Agreements already assigned: documents shared before the assignment were shared with the former tenant."""
    Dealing = apps.get_model("leases", "Dealing")
    LeaseDocument = apps.get_model("leases", "LeaseDocument")
    latest = {}
    for lease, on in (Dealing.objects.filter(kind="assignment", status="completed", completed_on__isnull=False)
                      .values_list("lease_id", "completed_on")):
        latest[lease] = max(on, latest.get(lease, on))
    for lease, on in latest.items():
        LeaseDocument.objects.filter(lease_id=lease, shared_with_tenant=True, created_at__date__lt=on).update(
            shared_with_tenant=False)


class Migration(migrations.Migration):

    dependencies = [("leases", "0014_m365_mail_calendar")]

    operations = [migrations.RunPython(stop_sharing, migrations.RunPython.noop)]
