# SPDX-License-Identifier: AGPL-3.0-or-later
"""The large estate trial in small (see apps/core/large_estate.py and the benchmark report of December 2026).

The busy pages must not run more database queries as the estate grows: on a county-sized estate the data standard
page once ran a query for every property (8,000), and the arrears and map pages took over half a minute. Each page
here is loaded on two estates, the second five times the size, and may run only a few more queries on it (a section
of My work appears only when it has something to show); a query for each record would add dozens."""
import pytest
from django.core.management import CommandError, call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.core.large_estate import Builder
from apps.core.models import ModuleSettings

PAGES = ["/", "/properties/", "/properties/map.geojson", "/properties/data-standard/", "/leases/", "/cases/",
         "/rents/", "/rents/arrears/", "/compliance/", "/maintenance/backlog/", "/maintenance/jobs/"]


def _queries(client, url):
    with CaptureQueriesContext(connection) as q:
        response = client.get(url)
    assert response.status_code == 200, url
    return len(q)


def _modules_on():
    s = ModuleSettings.load()
    s.rent_ledger_enabled = s.maintenance_enabled = s.compliance_enabled = True
    s.rent_income_code = s.rent_income_code or "EST-1000-9100"
    s.save()


@pytest.mark.django_db
def test_busy_pages_use_the_same_queries_however_large_the_estate(client, settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    _modules_on()
    small = Builder(scale=0.004, seed=1, out=lambda *a: None)
    small.build()
    client.force_login(small.surveyors[1])
    before = {url: _queries(client, url) for url in PAGES}
    # Five times as many properties, agreements, charges, cases, jobs and certificates
    Builder(scale=0.02, seed=2, prefix="LX", out=lambda *a: None).build()
    after = {url: _queries(client, url) for url in PAGES}
    grew = {url: (before[url], after[url]) for url in PAGES if after[url] > before[url] + 10}
    assert not grew, f"Pages that ran more queries on the larger estate (before, after): {grew}"


@pytest.mark.django_db
def test_the_large_estate_is_only_built_in_an_empty_database(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    settings.PHAEMA_DEMO_SITE = True
    with pytest.raises(CommandError, match="public test site"):
        call_command("make_large_estate", "--scale", "0.002")
    settings.PHAEMA_DEMO_SITE = False
    call_command("make_large_estate", "--scale", "0.002", stdout=open("/dev/null", "w"))  # noqa: SIM115
    with pytest.raises(CommandError, match="already holds"):
        call_command("make_large_estate", "--scale", "0.002")
