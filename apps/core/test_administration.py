# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Administration page, Edit records and the menu: links only, so each address keeps its own rules."""
import pytest
from django.contrib import admin
from django.urls import reverse

from apps.core.administration import ON_PAGE, RECORDS
from apps.core.models import ModuleSettings


@pytest.fixture
def people(db, make_user):
    return {role: make_user(role.lower(), role) for role in ("Administrators", "Surveyors", "Viewers")}


def _listed(client, url="/admin/"):
    return {m["model"]._meta.label_lower: m for app in client.get(url).context["app_list"] for m in app["models"]}


def test_every_kind_of_record_has_a_place():
    records = {f"{app}.{name}" for app, names in RECORDS.items() for name in names}
    registered = {model._meta.label_lower for model in admin.site._registry}
    assert not records & set(ON_PAGE)
    assert registered == records | set(ON_PAGE)  # a new admin class: add it to one list in administration.py


def test_administration_is_for_administrators(client, people):
    url = reverse("administration")
    assert client.get(url).status_code == 302
    for role, status in (("Viewers", 403), ("Surveyors", 403), ("Administrators", 200)):
        client.force_login(people[role])
        assert client.get(url).status_code == status
        assert (f'href="{url}"' in client.get("/").content.decode()) == (status == 200)
        assert ('href="/admin/"' in client.get("/").content.decode()) == (role != "Viewers")


def test_every_link_on_the_page_opens(client, people):
    client.force_login(people["Administrators"])
    ModuleSettings.load().save()
    ModuleSettings.objects.update(valuation_enabled=False, space_enabled=True, space_costing_enabled=True)
    page = client.get(reverse("administration"))
    rows = [row for section in page.context["sections"] for row in section["rows"]]
    shown = {row["model"]._meta.label_lower for row in rows if "model" in row}
    assert set(ON_PAGE) - shown == set() and len(rows) == len(shown) + 3  # and three pages that are not lists
    for row in rows:
        assert client.get(row["admin_url"]).status_code == 200, row["admin_url"]
    assert "Module off" in page.content.decode()


def test_administrators_find_records_and_settings_apart(client, people):
    client.force_login(people["Administrators"])
    listed = _listed(client)
    assert "properties.property" in listed and not set(listed) & set(ON_PAGE)
    # On a page opened from Administration, the side menu follows.
    side = client.get("/admin/cases/casetype/").context["available_apps"]
    assert [app["app_url"] for app in side][0] == "/administration/#people"
    assert client.get("/admin/properties/property/").context["available_apps"][0]["app_label"] == "properties"


def test_surveyors_see_what_they_can_change_and_can_ask_for_the_rest(client, people):
    client.force_login(people["Surveyors"])
    short, full = _listed(client), _listed(client, "/admin/?all=1")
    assert short and all(m["perms"]["change"] or m["perms"]["add"] for m in short.values())
    assert set(short) < set(full) and "cases.casetype" in full  # still there to read
    assert client.get("/admin/cases/casetype/").status_code == 200
