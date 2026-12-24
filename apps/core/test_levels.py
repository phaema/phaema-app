# SPDX-License-Identifier: AGPL-3.0-or-later
"""Surveyor levels: the council's names for them, and who can take reports and lists out of PHAEMA."""
from datetime import date, timedelta

import pytest
from django.apps import apps
from django.contrib.auth.models import Group
from django.http import HttpResponse
from django.urls import reverse

from apps.core.levels import DownloadsMiddleware, can_download, level_of
from apps.core.models import ApiToken, AuditEntry, ModuleSettings, StaffProfile, SurveyorLevel
from apps.reports.models import Report

# Pages with a list to download, and where the file is.
PAGES = ["/properties/", "/leases/", "/leases/events/", "/leases/parties/", "/leases/documents/", "/leases/rents-payable/",
         "/cases/", "/projects/", "/changes/", "/reports/", "/maintenance/jobs/", "/maintenance/planned/",
         "/maintenance/components/", "/compliance/", "/compliance/energy-certificates/", "/energy/works/",
         "/strategy/pipeline/"]


@pytest.fixture
def people(db, make_user):
    settings = ModuleSettings.load()
    for field in settings._meta.fields:
        if field.name.endswith("_enabled") and field.name.split("_")[0] in (
                "rent", "service", "maintenance", "compliance", "valuation", "space", "energy"):
            setattr(settings, field.name, True)
    settings.save()
    out = {"admin": make_user("ada", "Administrators"), "viewer": make_user("vic", "Viewers"),
           "plain": make_user("pat", "Surveyors")}
    for code in ("junior", "standard", "senior"):
        out[code] = make_user(code, "Surveyors", first_name=code.title(), last_name="Person")
        StaffProfile.objects.update_or_create(user=out[code], defaults={"level": code})
    return out


def test_there_are_three_levels_and_a_surveyor_starts_at_the_second(people):
    assert list(SurveyorLevel.objects.values_list("code", "name", "can_download", "can_share_reports")) == [
        ("junior", "Junior Surveyor", False, False), ("standard", "Surveyor", True, True),
        ("senior", "Senior Surveyor", True, True)]
    assert level_of(people["plain"]).code == "standard" and level_of(people["viewer"]) is None
    assert [can_download(people[p]) for p in ("admin", "viewer", "plain", "junior", "senior")] == [
        True, True, True, False, True]


@pytest.mark.parametrize("page", PAGES)
def test_a_junior_sees_the_list_but_has_no_download(client, people, page):
    def offers(html):
        return "format=xlsx" in html or "format=csv" in html

    client.force_login(people["junior"])
    seen = client.get(page)
    assert seen.status_code == 200 and not offers(seen.content.decode())
    wanted = {"format": "xlsx", "part": "lettings"}  # part is for the energy certificates page, which has two lists
    refused = client.get(page, wanted)
    if page != "/reports/":  # the list of reports is not itself a download
        assert refused.status_code == 403 and "Junior Surveyor" in refused.content.decode()
        client.force_login(people["standard"])
        assert client.get(page, wanted).status_code == 200
    client.force_login(people["standard"])
    if page != "/reports/" or Report.objects.exists():
        assert offers(client.get(page).content.decode())


def test_a_report_runs_on_screen_but_does_not_download(client, people):
    report = Report.objects.create(name="Everything", dataset="properties", columns=["reference"], owner=people["junior"])
    client.force_login(people["junior"])
    assert client.get(report.get_absolute_url()).status_code == 200
    for kind in ("xlsx", "csv"):
        assert client.get(report.get_absolute_url(), {"format": kind}).status_code == 403


def test_a_download_added_later_is_stopped_without_a_check_of_its_own(rf, people):
    """The check looks at what is sent, not at a list of pages."""
    request = rf.get("/something/new/")
    request.user, request.resolver_match = people["junior"], None
    for kind, status in (("text/csv; charset=utf-8", 403), ("text/html; charset=utf-8", 200), ("application/pdf", 200)):
        assert DownloadsMiddleware(lambda r, k=kind: HttpResponse("x", content_type=k))(request).status_code == status


def test_letters_and_stored_files_stay_open(client, people):
    from apps.properties.models import Property

    prop = Property.objects.create(reference="P1", name="Depot", property_type="building")
    client.force_login(people["junior"])
    assert client.get(reverse("properties:report", args=[prop.pk]), {"format": "docx"}).status_code == 200


def test_viewers_follow_the_councils_setting(client, people):
    client.force_login(people["viewer"])
    assert client.get("/properties/", {"format": "csv"}).status_code == 200
    ModuleSettings.objects.update(viewers_can_download=False)
    ModuleSettings.load().save()
    refused = client.get("/properties/", {"format": "csv"})
    assert refused.status_code == 403 and "contributors and viewers" in refused.content.decode()


def test_the_api_is_not_a_way_round(client, people):
    client.force_login(people["junior"])
    assert client.get("/api/properties/").status_code == 403
    client.force_login(people["standard"])
    assert client.get("/api/properties/").status_code == 200
    client.logout()
    # A token is made by an administrator, who chooses what it is for.
    token = ApiToken(name="Map", user=people["junior"], expires_on=date.today() + timedelta(days=30))
    key = token.issue()
    token.save()
    assert client.get("/api/properties/", headers={"authorization": f"Bearer {key}"}).status_code == 200


def _post(**extra):
    return {"name": "Mine", "col_reference": "1", "shared": "1", **extra}


def test_only_some_levels_share_a_report_with_everyone(client, people):
    for who, shared in (("junior", False), ("standard", True)):
        client.force_login(people[who])
        page = client.get("/reports/new/", {"dataset": "properties"}).content.decode()
        assert ("Share this report with everyone" in page) == shared
        client.post("/reports/new/?dataset=properties", _post(name=who))
        assert Report.objects.get(name=who).shared == shared
    # Someone moved to a level that cannot share keeps a report already shared as it is.
    StaffProfile.objects.filter(user=people["standard"]).update(level="junior")
    report = Report.objects.get(name="standard")
    client.post(reverse("reports:edit", args=[report.pk]), _post(name="standard", shared=""))
    report.refresh_from_db()
    assert report.shared


def test_the_council_names_the_levels(client, people):
    client.force_login(people["admin"])
    page = client.get("/admin/core/surveyorlevel/")
    assert page.status_code == 200 and "Surveyor levels" in client.get("/administration/").content.decode()
    rows = list(SurveyorLevel.objects.all())
    data = {"form-TOTAL_FORMS": 3, "form-INITIAL_FORMS": 3, "_save": "Save"}
    for i, (level, name) in enumerate(zip(rows, ("Graduate", "Estates Officer", "Principal"), strict=True)):
        data |= {f"form-{i}-id": level.pk, f"form-{i}-name": name, f"form-{i}-can_download": "on"}
    assert client.post("/admin/core/surveyorlevel/", data).status_code == 302
    assert list(SurveyorLevel.objects.values_list("name", flat=True)) == ["Graduate", "Estates Officer", "Principal"]
    assert AuditEntry.objects.filter(changes__has_key="name").exists()
    # The names are used on the user record, in the list of users and beside the person's own name.
    form = client.get(reverse("admin:auth_user_change", args=[people["junior"].pk])).content.decode()
    assert ">Graduate</option>" in form and "Principal" in form and "First level" not in form
    assert "Estates Officer" in client.get("/admin/auth/user/").content.decode()
    client.force_login(people["junior"])
    assert "Junior Person (Graduate)" in client.get("/properties/").content.decode()
    assert client.get("/properties/", {"format": "xlsx"}).status_code == 200


def test_levels_are_for_administrators_and_there_are_always_three(client, people):
    level = SurveyorLevel.objects.first()
    client.force_login(people["admin"])
    assert client.get("/admin/core/surveyorlevel/add/").status_code == 403
    assert client.get(f"/admin/core/surveyorlevel/{level.pk}/delete/").status_code == 403
    client.force_login(people["senior"])
    client.post(f"/admin/core/surveyorlevel/{level.pk}/change/", {"name": "Boss", "can_download": "on"})
    level.refresh_from_db()
    assert level.name == "Junior Surveyor" and not level.can_download


def test_levels_are_kept_when_someone_stops_being_a_surveyor(people):
    junior = people["junior"]
    junior.groups.set([Group.objects.get(name="Viewers")])
    junior = type(junior).objects.get(pk=junior.pk)
    assert level_of(junior) is None and can_download(junior)
    assert apps.get_model("core", "StaffProfile").objects.get(user=junior).level == "junior"
