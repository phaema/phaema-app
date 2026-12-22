# SPDX-License-Identifier: AGPL-3.0-or-later
from django.db import migrations


def say_who_sent_them(apps, schema_editor):
    """Documents contractors have already sent: each was stored just before its firm's "work done" update."""
    JobDocument = apps.get_model("maintenance", "JobDocument")
    JobUpdate = apps.get_model("maintenance", "JobUpdate")
    for doc in JobDocument.objects.filter(from_contractor=True, contractor__isnull=True):
        update = (JobUpdate.objects.filter(job_id=doc.job_id, kind="completed", account__isnull=False,
                                           created_at__gte=doc.created_at)
                  .select_related("account").order_by("created_at", "pk").first())
        if update is not None:
            JobDocument.objects.filter(pk=doc.pk).update(contractor_id=update.account.contractor_id)


class Migration(migrations.Migration):

    dependencies = [("maintenance", "0006_contractor_documents")]

    operations = [migrations.RunPython(say_who_sent_them, migrations.RunPython.noop)]
