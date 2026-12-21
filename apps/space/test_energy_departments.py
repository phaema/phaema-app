# SPDX-License-Identifier: AGPL-3.0-or-later
"""Departments and energy: their buildings' energy on their own page, and meter readings they send for the managing
surveyor to check."""
from datetime import date, timedelta
from decimal import Decimal as D

from apps.core.models import ModuleSettings
from apps.energy.models import Consumption, EnergySettings, Fuel, Meter, MeterReading

from .test_costs import setup  # noqa: F401  (the fixture)
from .test_occupier_contacts import _client, people  # noqa: F401


def _switch(see=True, read=True):
    modules = ModuleSettings.load()
    modules.energy_enabled = True
    modules.save()
    settings = EnergySettings.load()
    settings.departments_see_energy, settings.departments_send_readings = see, read
    settings.save()


def test_departments_see_energy_and_send_readings(people):  # noqa: F811
    building = people["building"]
    url = f"/occupier/building/{building.pk}/"
    meter = Meter.objects.create(property=building, fuel=Fuel.objects.get(code="electricity"), name="Main")
    Consumption.objects.create(meter=meter, period_from=date(2025, 4, 1), period_to=date(2026, 3, 31),
                               quantity=D("120000"))
    lee, head = _client(people["lee"]), _client(people["head"])
    assert "Send a meter reading" not in lee.get(url).content.decode()   # module off
    _switch(see=True, read=False)
    page = head.get(url).content.decode()
    assert "120,000" in page and "Send a meter reading" not in page       # readers see, never send
    assert "Send a meter reading" not in lee.get(url).content.decode()
    assert lee.get(f"{url}meter-reading/").status_code == 404
    _switch(see=False, read=True)
    page = lee.get(url).content.decode()
    assert "120,000" not in page and "Send a meter reading" in page
    assert head.get(f"{url}meter-reading/").status_code == 404
    today = date.today()
    lee.post(f"{url}meter-reading/", {"meter": meter.pk, "value": "1000", "read_on": (today - timedelta(days=30))
                                      .isoformat()})
    response = lee.post(f"{url}meter-reading/", {"meter": meter.pk, "value": "1,450", "read_on": today.isoformat()})
    assert response.status_code == 302
    sent = MeterReading.objects.get(meter=meter, read_on=today)
    assert sent.from_department and sent.entered_by == people["lee"] and sent.value == D("1450")
    made = Consumption.objects.get(meter=meter, source="readings")
    assert made.quantity == D("450")
    bad = lee.post(f"{url}meter-reading/", {"meter": meter.pk, "value": "abc", "read_on": "2099-01-01"})
    assert "Enter the reading as a number" in bad.content.decode()
    # The managing surveyor sees it in My work and checks it.
    sam = _client(people["sam"])
    assert "Meter reading from a department to check" in sam.get("/?view=mine").content.decode()
    check_url = f"/energy/reading/{sent.pk}/check/"
    assert "450" in sam.get(check_url).content.decode()
    assert _client(people["nobody"]).get(check_url).status_code in (302, 403, 404)
    sam.post(check_url, {"action": "check"})
    sent.refresh_from_db()
    assert sent.checked_by == people["sam"] and sent.checked_on == today


def test_readings_never_count_twice_over_bills(people):  # noqa: F811
    from apps.energy import readings

    meter = Meter.objects.create(property=people["building"], fuel=Fuel.objects.get(code="natural_gas"), name="Gas")
    Consumption.objects.create(meter=meter, period_from=date(2026, 1, 1), period_to=date(2026, 1, 31),
                               quantity=D("5000"), source="bill")
    for day, value in ((date(2026, 1, 10), "100"), (date(2026, 1, 20), "900"), (date(2026, 3, 1), "2000"),
                       (date(2026, 4, 1), "2600")):
        MeterReading.objects.create(meter=meter, read_on=day, value=D(value))
    readings.rebuild(meter)
    made = list(Consumption.objects.filter(meter=meter, source="readings"))
    # Only March counts: the earlier periods overlap the January bill, so those readings are kept as a check.
    assert [(u.period_from, u.period_to, u.quantity) for u in made] == [(date(2026, 3, 1), date(2026, 3, 31),
                                                                          D("600"))]
