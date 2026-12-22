# SPDX-License-Identifier: AGPL-3.0-or-later
from django.db import migrations
from django.db.models import F
from django.db.models.functions import Coalesce, Greatest


def keep_approvals(apps, schema_editor):
    """An order approved before PHAEMA recorded the amount was approved for what the job costs now."""
    Job = apps.get_model("maintenance", "Job")
    Job.objects.filter(approval_status="approved", approved_amount__isnull=True).update(
        approved_amount=Greatest(Coalesce(F("estimate"), F("actual_cost")), Coalesce(F("actual_cost"), F("estimate"))))


class Migration(migrations.Migration):
    dependencies = [("maintenance", "0008_approval_covers_what_was_approved")]
    operations = [migrations.RunPython(keep_approvals, migrations.RunPython.noop)]
