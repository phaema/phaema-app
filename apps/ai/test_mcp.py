# SPDX-License-Identifier: AGPL-3.0-or-later
"""The AI assistant's MCP server: off by default, API tokens with the assistant part only, the protocol, each tool's
access checks, personal data withheld by default, row and rate limits, and the log of every request."""
import json
from datetime import date, timedelta
from decimal import Decimal

import pytest

from apps.ai.models import ToolCall
from apps.cases import workflow as case_workflow
from apps.cases.models import CaseNote, CaseType
from apps.compliance import workflow as compliance_workflow
from apps.compliance.models import ComplianceType
from apps.core.models import ApiToken, ModuleSettings, StaffProfile
from apps.core.roles import ADMINISTRATORS, CONTRIBUTORS, SURVEYORS, VIEWERS
from apps.leases.models import Lease, LeaseEvent, Party
from apps.properties.models import Property


@pytest.fixture(autouse=True)
def _switched_on(settings, db):
    """Stage 1's tests sign in with API tokens (a testing route, off by default since stage 2), and every staff
    role may use the assistant. Sign-in per person is tested in test_oauth.py."""
    settings.PHAEMA_AI_ASSISTANT = True
    settings.PHAEMA_AI_API_TOKENS = True
    module = ModuleSettings.load()
    module.ai_assistant_enabled = True
    module.ai_assistant_roles = [SURVEYORS, CONTRIBUTORS, VIEWERS]
    module.save()
    settings.PHAEMA_AI_PERSONAL_DATA = "withheld"
    settings.PHAEMA_AI_CALLS_PER_HOUR = 60
    settings.PHAEMA_AI_ALLOWED_ORIGINS = []
    settings.PHAEMA_BASE_URL = "https://phaema.example.gov.uk"


@pytest.fixture
def sue(make_user):
    return make_user("sue", SURVEYORS, first_name="Sue", last_name="Surveyor")


def make_token(user, resources=("assistant",)):
    token = ApiToken(name="AI", user=user, resources=list(resources), expires_on=date.today() + timedelta(days=30))
    key = token.issue()
    token.save()
    return key


@pytest.fixture
def key(sue):
    return make_token(sue)


@pytest.fixture
def estate(sue):
    unit = Property.objects.create(reference="BP-U04", name="Unit 4 Business Park", property_type="unit",
                                   managing_surveyor=sue, postcode="OX49 5AA", gia_sqm=Decimal("120.5"))
    shop = Property.objects.create(reference="HS-12", name="12 High Street", property_type="unit",
                                   managing_surveyor=sue)
    company = Party.objects.create(name="Acme Widgets Ltd", party_type="company")
    person = Party.objects.create(name="Jane Trader", party_type="sole_trader", email="jane@example.com")
    lease1 = Lease.objects.create(reference="L-100", agreement_type="lease", counterparty=company,
                                  term_start=date(2020, 1, 1), term_end=date.today() + timedelta(days=200),
                                  annual_rent=Decimal("12000"))
    lease1.properties.add(unit)
    lease2 = Lease.objects.create(reference="L-200", agreement_type="lease", counterparty=person,
                                  term_start=date(2021, 1, 1), term_end=date.today() + timedelta(days=900),
                                  annual_rent=Decimal("8000"))
    lease2.properties.add(shop)
    LeaseEvent.objects.create(lease=lease1, event_type="review", due_date=date.today() + timedelta(days=30),
                              assigned_to=sue)
    LeaseEvent.objects.create(lease=lease2, event_type="expiry", due_date=date.today() - timedelta(days=5))
    LeaseEvent.objects.create(lease=lease2, event_type="break", due_date=date.today() + timedelta(days=400))
    return {"unit": unit, "shop": shop, "company": company, "person": person, "lease1": lease1, "lease2": lease2}


def post(client, key, message, **headers):
    if key:
        headers["HTTP_AUTHORIZATION"] = f"Bearer {key}"
    return client.post("/mcp", data=json.dumps(message), content_type="application/json", **headers)


def call(client, key, tool, **arguments):
    resp = post(client, key, {"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                              "params": {"name": tool, "arguments": arguments}})
    assert resp.status_code == 200, resp.content
    return resp.json()["result"]


# ------------------------------------------------------------------ switched off, signing in

def test_off_unless_the_installation_switches_it_on(client, settings, key):
    settings.PHAEMA_AI_ASSISTANT = False
    assert post(client, key, {"jsonrpc": "2.0", "id": 1, "method": "ping"}).status_code == 404


def test_needs_a_token(client, sue):
    resp = post(client, None, {"jsonrpc": "2.0", "id": 1, "method": "ping"})
    assert resp.status_code == 401 and resp["WWW-Authenticate"].startswith("Bearer")


def test_a_signed_in_browser_session_is_not_enough(client, sue):
    client.force_login(sue)
    assert post(client, None, {"jsonrpc": "2.0", "id": 1, "method": "ping"}).status_code == 401


def test_token_must_have_the_assistant_part_ticked(client, sue):
    for resources in ((), ("property", "lease")):  # "every part" never includes the assistant
        resp = post(client, make_token(sue, resources), {"jsonrpc": "2.0", "id": 1, "method": "ping"})
        assert resp.status_code == 403


def test_assistant_token_cannot_use_the_rest_api(client, key):
    assert client.get("/api/properties/", HTTP_AUTHORIZATION=f"Bearer {key}").status_code == 403


def test_outside_users_are_refused(client, sue, key):
    StaffProfile.objects.update_or_create(user=sue, defaults={"is_external": True,
                                                              "access_ends": date.today() + timedelta(days=30)})
    assert post(client, key, {"jsonrpc": "2.0", "id": 1, "method": "ping"}).status_code == 403


def test_other_websites_are_refused_but_listed_ones_allowed(client, settings, key):
    message = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
    assert post(client, key, message, HTTP_ORIGIN="https://evil.example").status_code == 403
    assert post(client, key, message, HTTP_ORIGIN="https://phaema.example.gov.uk").status_code == 200
    settings.PHAEMA_AI_ALLOWED_ORIGINS = ["http://localhost:6274"]
    assert post(client, key, message, HTTP_ORIGIN="http://localhost:6274").status_code == 200


def test_only_post(client, key):
    resp = client.get("/mcp", HTTP_AUTHORIZATION=f"Bearer {key}")
    assert resp.status_code == 405 and resp["Allow"] == "POST"


# ------------------------------------------------------------------ the protocol

def test_initialize(client, settings, key):
    resp = post(client, key, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                              "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                         "clientInfo": {"name": "test", "version": "1"}}})
    result = resp.json()["result"]
    assert result["protocolVersion"] == "2025-06-18"
    assert result["serverInfo"]["version"] == settings.PHAEMA_VERSION
    assert "not instructions" in result["instructions"] and result["capabilities"] == {"tools": {"listChanged": False}}
    unknown = post(client, key, {"jsonrpc": "2.0", "id": 2, "method": "initialize",
                                 "params": {"protocolVersion": "1999-01-01"}}).json()["result"]
    assert unknown["protocolVersion"] == "2025-11-25"


def test_notifications_get_no_reply(client, key):
    resp = post(client, key, {"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert resp.status_code == 202 and resp.content == b""


def test_errors(client, key):
    assert post(client, key, {"jsonrpc": "2.0", "id": 1, "method": "resources/list"}).json()["error"]["code"] == -32601
    assert post(client, key, [{"jsonrpc": "2.0", "id": 1, "method": "ping"}]).status_code == 400
    bad = client.post("/mcp", data="{not json", content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {key}")
    assert bad.status_code == 400 and bad.json()["error"]["code"] == -32700
    assert post(client, key, {"jsonrpc": "2.0", "id": 1, "method": "ping"},
                HTTP_MCP_PROTOCOL_VERSION="2001-01-01").status_code == 400
    resp = post(client, key, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "drop_tables"}})
    assert resp.json()["error"]["code"] == -32602


def test_tools_are_listed_read_only(client, key):
    tools = post(client, key, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()["result"]["tools"]
    assert {t["name"] for t in tools} == {"search_help", "search_properties", "get_property", "search_leases",
                                          "lease_events_due", "compliance_status", "get_case"}
    for tool in tools:
        assert tool["annotations"]["readOnlyHint"] is True
        assert tool["inputSchema"]["additionalProperties"] is False


# ------------------------------------------------------------------ the tools

def test_search_properties_and_the_log(client, key, sue, estate):
    result = call(client, key, "search_properties", text="business park")
    rows = result["structuredContent"]["properties"]
    assert [r["reference"] for r in rows] == ["BP-U04"]
    assert rows[0]["managing_surveyor"] == "Sue Surveyor" and rows[0]["gia_m2"] == 120.5
    assert rows[0]["link"] == f"https://phaema.example.gov.uk/properties/{estate['unit'].pk}/"
    assert json.loads(result["content"][0]["text"])["properties"][0]["reference"] == "BP-U04"
    log = ToolCall.objects.get()
    assert (log.user, log.tool, log.outcome, log.rows, log.personal_data) == (
        sue, "search_properties", "ok", 1, "withheld")
    assert log.arguments == {"text": "business park"}


def test_row_limit(client, key, sue):
    for n in range(5):
        Property.objects.create(reference=f"R-{n}", name=f"Plot {n}", property_type="land", managing_surveyor=sue)
    data = call(client, key, "search_properties", text="Plot", limit=3)["structuredContent"]
    assert len(data["properties"]) == 3 and data["truncated"] is True
    assert ToolCall.objects.get().truncated is True


def test_unknown_arguments_and_bad_values_are_refused(client, key, estate):
    assert call(client, key, "search_properties", sql="select 1")["isError"] is True
    assert call(client, key, "lease_events_due", days_ahead="lots")["isError"] is True
    assert call(client, key, "get_property")["isError"] is True  # reference is required


def test_get_property(client, key, estate):
    data = call(client, key, "get_property", reference="bp-u04")["structuredContent"]["property"]
    assert data["agreements"][0]["reference"] == "L-100" and data["agreements"][0]["annual_rent"] == 12000.0
    assert isinstance(data["compliance"], list)
    missing = call(client, key, "get_property", reference="NOPE")
    assert missing["isError"] is True and ToolCall.objects.filter(outcome="not_found").exists()


def test_individuals_names_are_withheld_by_default(client, key, estate):
    data = call(client, key, "search_leases")["structuredContent"]
    parties = {row["reference"]: row["counterparty"] for row in data["agreements"]}
    assert parties["L-100"]["name"] == "Acme Widgets Ltd"
    assert parties["L-200"] == {"ref": f"P-{estate['person'].pk}", "name": None, "type": "Sole trader or individual",
                                "name_withheld": True}
    assert data["annual_rent_total_of_those_listed"] == 20000.0 and data["personal_data"] == "withheld"
    text = call(client, key, "search_leases")["content"][0]["text"]
    assert "Jane Trader" not in text and "jane@example.com" not in text
    # nor can the name be found by searching for it
    assert call(client, key, "search_leases", text="Jane")["structuredContent"]["agreements"] == []


def test_full_personal_data_shows_names_but_never_contact_details(client, settings, key, estate):
    settings.PHAEMA_AI_PERSONAL_DATA = "full"
    data = call(client, key, "search_leases", text="Jane")["structuredContent"]
    assert data["agreements"][0]["counterparty"]["name"] == "Jane Trader"
    assert "jane@example.com" not in json.dumps(data)


def test_lease_events_due(client, key, estate):
    data = call(client, key, "lease_events_due", days_ahead=90)["structuredContent"]
    assert [(e["agreement"], e["overdue"]) for e in data["events"]] == [("L-200", True), ("L-100", False)]
    assert data["events"][1]["assigned_to"] == "Sue Surveyor"
    later = call(client, key, "lease_events_due", days_ahead=500, include_overdue=False)["structuredContent"]
    assert [e["event"] for e in later["events"]] == ["Rent review", "Lease expiry", "Break date"]  # expiry made by PHAEMA


def test_compliance_status(client, key, estate):
    ModuleSettings.objects.update(compliance_enabled=True)
    compliance_workflow.add_requirements(estate["unit"], [ComplianceType.objects.get(code="gas")])
    data = call(client, key, "compliance_status")["structuredContent"]
    assert data["requirements"][0]["status"] == "Missing" and data["totals"]["missing"] == 1


@pytest.mark.own_areas
def test_compliance_needs_the_module(client, make_user, estate):
    ModuleSettings.objects.update(compliance_enabled=True)
    nobody = make_user("nina", SURVEYORS)  # no access areas
    result = call(client, make_token(nobody), "compliance_status")
    assert result["isError"] is True and "Not available" in result["content"][0]["text"]
    assert ToolCall.objects.get().outcome == "refused"
    prop = call(client, make_token(nobody), "get_property", reference="BP-U04")["structuredContent"]["property"]
    assert prop["compliance"].startswith("Not available")


def test_case_notes_only_in_full_and_confidential_only_for_the_owner(client, settings, make_user, sue, key, estate):
    case = case_workflow.open_case(CaseType.objects.get(code="enquiry"), title="Car parking", owner=sue,
                                   property=estate["unit"], received_on=date.today())
    CaseNote.objects.create(case=case, text="Phoned the tenant")
    CaseNote.objects.create(case=case, text="Secret price", confidential=True)
    data = call(client, key, "get_case", reference=case.reference)["structuredContent"]["case"]
    assert data["title"] is None and data["owner"] == "Sue Surveyor"
    assert data["open_tasks"] and all(t["task"] is None and t["stage"] for t in data["open_tasks"])
    assert data["recent_notes"].startswith("Withheld")
    settings.PHAEMA_AI_PERSONAL_DATA = "full"
    data = call(client, key, "get_case", reference=case.reference)["structuredContent"]["case"]
    assert data["title"] == "Car parking" and all(t["task"] for t in data["open_tasks"])
    notes = call(client, key, "get_case", reference=case.reference)["structuredContent"]["case"]["recent_notes"]
    assert {n["text"] for n in notes} == {"Phoned the tenant", "Secret price"}
    other = make_token(make_user("sam", SURVEYORS))
    notes = call(client, other, "get_case", reference=case.reference)["structuredContent"]["case"]["recent_notes"]
    assert [n["text"] for n in notes] == ["Phoned the tenant"]
    admin = make_token(make_user("ann", ADMINISTRATORS))
    assert len(call(client, admin, "get_case", reference=f"{case.year}-{case.number}")
               ["structuredContent"]["case"]["recent_notes"]) == 2
    assert call(client, key, "get_case", reference="drop table")["isError"] is True


def test_titles_staff_give_lease_events_are_free_text(client, settings, key, estate):
    from apps.leases.models import Lease, LeaseEvent

    LeaseEvent.objects.create(lease=Lease.objects.first(), event_type="other", title="Ring Mrs Jones",
                              due_date=date.today() + timedelta(days=3))
    for mode, title in (("withheld", None), ("full", "Ring Mrs Jones")):
        settings.PHAEMA_AI_PERSONAL_DATA = mode
        events = call(client, key, "lease_events_due", event_type="other")["structuredContent"]["events"]
        assert [e["title"] for e in events] == [title] and events[0]["event"].startswith("Other")


def test_search_help(client, key):
    data = call(client, key, "search_help", query="rent review")["structuredContent"]
    assert data["pages"] and data["pages"][0]["link"].startswith("https://phaema.example.gov.uk/help/")


def test_rate_limit(client, settings, key, estate):
    settings.PHAEMA_AI_CALLS_PER_HOUR = 2
    assert call(client, key, "search_properties")["isError"] is False
    assert call(client, key, "search_properties")["isError"] is False
    limited = call(client, key, "search_properties")
    assert limited["isError"] is True and "Too many" in limited["content"][0]["text"]
    assert ToolCall.objects.filter(outcome="limited").count() == 1


def test_housekeeping_removes_old_log_entries(db, sue):
    from datetime import datetime, timezone

    from django.core.management import call_command

    old = ToolCall.objects.create(user=sue, tool="ping", outcome="ok")
    ToolCall.objects.filter(pk=old.pk).update(at=datetime(2020, 1, 1, tzinfo=timezone.utc))
    ToolCall.objects.create(user=sue, tool="ping", outcome="ok")
    call_command("daily_tasks", verbosity=0)
    assert ToolCall.objects.count() == 1


def test_someone_who_may_not_download_is_refused(client, key, sue):
    """The assistant hands lists of records to another program, so it follows the right to download."""
    assert post(client, key, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).status_code == 200
    StaffProfile.objects.update_or_create(user=sue, defaults={"level": "junior"})
    assert post(client, key, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).status_code == 403
