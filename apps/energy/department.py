# SPDX-License-Identifier: AGPL-3.0-or-later
"""What departments (occupiers' property liaisons and read-only contacts) see and send: their buildings' energy,
and meter readings, when the council switches these on."""
from datetime import date

from apps.core.access import switched_on

from . import carbon
from .models import EnergySettings, Meter, MeterReading


def _on(flag):
    if not switched_on("energy"):
        return False
    return bool(getattr(EnergySettings.load(), flag))


def shows_energy():
    return _on("departments_see_energy")


def takes_readings():
    return _on("departments_send_readings")


def building_years(prop, count=3):
    """The building's last complete years and this year so far, as on the energy page, newest first."""
    latest = carbon.last_complete_year()
    years = carbon.property_years(prop, range(latest - count + 1, latest + 2))
    return [y for y in reversed(years) if y.fuels]


def meters(prop, on=None):
    """Meters in use on the building and its parts that a department can read."""
    ids = {prop.pk, *prop._descendant_ids()}
    return [m for m in Meter.objects.filter(property_id__in=ids).select_related("fuel", "property")
            .order_by("fuel__order", "name") if m.in_use(on or date.today())]


def to_check(user):
    """Readings sent by departments, not yet checked, for meters on properties this person manages."""
    return (MeterReading.objects.filter(from_department=True, checked_on__isnull=True,
                                        meter__property__managing_surveyor=user)
            .select_related("meter__property", "meter__fuel"))
