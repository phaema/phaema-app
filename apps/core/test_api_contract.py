# SPDX-License-Identifier: AGPL-3.0-or-later
"""The interfaces other systems use match docs/api-contract.json, and a breaking change is recognised as one."""
import copy
import io

import pytest
from django.core.management import CommandError, call_command

from apps.core import api_contract
from apps.properties.models import Property


@pytest.fixture(scope="module")
def now():
    return api_contract.build()


def test_the_interfaces_match_the_agreed_description(now):
    agreed, _accepted = api_contract.load()
    breaking, safe = api_contract.compare(agreed, now)
    assert now == agreed, (
        "An interface other systems use has changed. Read docs/api-changes.md.\n"
        f"Would break a connected system: {breaking or 'nothing'}\nBreaks nothing: {safe or 'nothing'}\n"
        "If this is what you want, run: python manage.py api_contract --update")


def test_it_describes_what_connected_systems_use(now):
    api = now["rest api"]
    assert {"GET /api/properties/", "PATCH /api/leases/{id}/", "DELETE /api/titles/{id}/"} <= set(api["addresses"])
    assert set(api["addresses"]["GET /api/properties/"]["parameters"]) == {
        "page", "property_type", "holding_purpose", "portfolio", "occupation", "uprn"}
    assert api["records"]["Lease"]["annual_rent"] == {"type": "string (decimal)", "digits": 10, "decimals": 2}
    assert api["records"]["Property"]["uprn"]["may be empty"] is True
    assert "quarterly" in api["records"]["Lease"]["rent_frequency"]["choices"]
    assert "phaema_url" in now["map layers"]["properties"]
    assert api_contract.compare(now, now) == ([], [])


def _records(d):
    return d["rest api"]["records"]


def _list(d):
    return d["rest api"]["addresses"]["GET /api/properties/"]


BREAKING = {
    "field removed": lambda d: _records(d)["Property"].pop("name"),
    "field type": lambda d: _records(d)["Property"]["easting"].update(type="string"),
    "fewer decimals": lambda d: _records(d)["Lease"]["annual_rent"].update(decimals=0),
    "fewer digits": lambda d: _records(d)["Lease"]["annual_rent"].update(digits=8),
    "shorter text": lambda d: _records(d)["Property"]["town"].update(maxLength=50),
    "new limit": lambda d: _records(d)["Property"]["services_notes"].update(maxLength=50),
    "higher minimum": lambda d: _records(d)["Property"]["storeys"].update(minimum=1),
    "choice removed": lambda d: _records(d)["Lease"]["rent_frequency"]["choices"].remove("quarterly"),
    "choices imposed": lambda d: _records(d)["Property"]["town"].update(choices=["Watlington"]),
    "now required": lambda d: _records(d)["Property"]["town"].update(required=True),
    "now read only": lambda d: _records(d)["Property"]["town"].update({"read only": True}),
    "can now be null": lambda d: _records(d)["Property"]["town"].update({"may be null": True}),
    "null refused": lambda d: _records(d)["Property"]["storeys"].pop("may be null"),
    "empty refused": lambda d: _records(d)["Property"]["uprn"].pop("may be empty"),
    "new required field": lambda d: _records(d)["Property"].update(colour={"type": "string", "required": True}),
    "address removed": lambda d: d["rest api"]["addresses"].pop("GET /api/properties/"),
    "answer changed": lambda d: _list(d)["answers"]["200"].update({"application/json": "Property"}),
    "filter removed": lambda d: _list(d)["parameters"].pop("uprn"),
    "new required filter": lambda d: _list(d)["parameters"].update(year={"type": "integer", "required": True}),
    "sign-in removed": lambda d: _list(d)["sign in"].remove("apiToken"),
    "sign-in changed": lambda d: d["rest api"]["sign in"]["apiToken"].update(scheme="digest"),
    "no longer accepts": lambda d: d["rest api"]["addresses"]["POST /api/properties/"].pop("accepts"),
    "layer removed": lambda d: d["map layers"]["collections"].remove("sites"),
    "layer property removed": lambda d: d["map layers"]["properties"].remove("uprn"),
    "dataset removed": lambda d: d["open data"].pop("land-and-assets"),
    "format removed": lambda d: d["open data"]["land-and-assets"]["formats"].remove("csv"),
    "open data column first": lambda d: d["open data"]["land-and-assets"]["columns"].insert(0, ["x", "X"]),
    "finance column renamed": lambda d: d["finance export"]["columns"][3].__setitem__(0, "Credits"),
    "finance columns swapped": lambda d: d["finance export"]["columns"].reverse(),
    "health check moved": lambda d: d["other addresses"].update({"health check": "/up/"}),
}
SAFE = {
    "new field": lambda d: _records(d)["Property"].update(colour={"type": "string"}),
    "new read-only field": lambda d: _records(d)["Property"].update(
        colour={"type": "string", "required": True, "read only": True}),
    "new choice": lambda d: _records(d)["Lease"]["rent_frequency"]["choices"].append("weekly"),
    "longer text": lambda d: _records(d)["Property"]["town"].update(maxLength=200),
    "limit lifted": lambda d: _records(d)["Property"]["town"].pop("maxLength"),
    "marked deprecated": lambda d: _records(d)["Property"]["town"].update(deprecated=True),
    "no longer required": lambda d: _records(d)["Title"]["tenure"].pop("required"),
    "new address": lambda d: d["rest api"]["addresses"].update({"GET /api/new/": _list(d)}),
    "address marked deprecated": lambda d: _list(d).update(deprecated=True),
    "new filter": lambda d: _list(d)["parameters"].update(town={"type": "string", "in": "query"}),
    "new record": lambda d: _records(d).update(New={"id": {"type": "integer"}}),
    "new dataset": lambda d: d["open data"].update(new={"formats": ["csv"], "columns": [["a", "A"]]}),
    "finance column last": lambda d: d["finance export"]["columns"].append(["New", "text"]),
}


@pytest.mark.parametrize("change", BREAKING.values(), ids=BREAKING.keys())
def test_breaking_changes_are_recognised(now, change):
    after = copy.deepcopy(now)
    change(after)
    breaking, _safe = api_contract.compare(now, after)
    assert breaking


@pytest.mark.parametrize("change", SAFE.values(), ids=SAFE.keys())
def test_additions_are_not_called_breaking(now, change):
    after = copy.deepcopy(now)
    change(after)
    breaking, safe = api_contract.compare(now, after)
    assert not breaking and safe


def _run(*args, **kwargs):
    out = io.StringIO()
    call_command("api_contract", *args, stdout=out, **kwargs)
    return out.getvalue()


def test_the_command_records_changes_and_asks_for_a_reason(now, tmp_path, monkeypatch):
    path = tmp_path / "contract.json"
    monkeypatch.setattr(api_contract, "PATH", path)
    api_contract.save(now, [])
    assert "Nothing has changed" in _run()
    with pytest.raises(CommandError, match="together with --update"):
        _run(breaking="tidying")

    before = copy.deepcopy(now)  # as if a field had been added since
    _records(before)["Property"].pop("town")
    api_contract.save(before, [])
    with pytest.raises(CommandError, match="out of date"):
        _run()
    _run("--update")
    assert api_contract.load() == (now, [])

    _records(before)["Property"]["town_name"] = {"type": "string"}  # as if a field had been renamed
    api_contract.save(before, [])
    with pytest.raises(CommandError, match="Not updated"):
        _run("--update")
    assert api_contract.load()[0] == before
    _run("--update", breaking="One name for towns")
    agreed, accepted = api_contract.load()
    assert agreed == now
    assert accepted[0]["reason"] == "One name for towns"
    assert accepted[0]["changes"] == ["REST API: Property: field town_name removed"]


@pytest.mark.django_db
def test_the_described_filters_work(admin_client):
    Property.objects.create(reference="T1", name="Depot", property_type="building", uprn="123")
    Property.objects.create(reference="T2", name="Yard", property_type="land", uprn="456")
    for query in ("uprn=123", "property_type=building"):
        found = admin_client.get(f"/api/properties/?{query}").json()["results"]
        assert [p["reference"] for p in found] == ["T1"]
