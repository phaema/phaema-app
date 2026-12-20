# SPDX-License-Identifier: AGPL-3.0-or-later
"""Turning meter readings into energy use: each pair of readings in date order gives the use between them. The
periods made from readings are rebuilt whenever a reading is added, changed or removed; use entered from bills or
files is left alone."""
from django.db import transaction

from .models import Consumption


@transaction.atomic
def rebuild(meter):
    """Returns the readings that went down (a meter changed or read wrongly), which make no period."""
    Consumption.objects.filter(meter=meter, source=Consumption.Source.READINGS).delete()
    readings = list(meter.readings.order_by("read_on"))
    backwards = []
    for before, after in zip(readings, readings[1:]):
        if after.value < before.value:
            backwards.append(after)
            continue
        Consumption.objects.create(
            meter=meter, period_from=before.read_on, period_to=after.read_on - _day(), quantity=after.value - before.value,
            source=Consumption.Source.READINGS, estimated=before.estimated or after.estimated,
            notes=f"Readings {before.value} to {after.value}")
    return backwards


def _day():
    from datetime import timedelta

    return timedelta(days=1)
