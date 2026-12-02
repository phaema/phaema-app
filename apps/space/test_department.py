# SPDX-License-Identifier: AGPL-3.0-or-later
"""Departments' later stages: building safety at a glance, occupancy counts, public use figures, the yearly
confirmation and costs to the department behind the council switch."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core import mail
from django.test import Client

from apps.core.models import Heartbeat, ModuleSettings
from apps.space import department
from apps.space.models import OccupancyCount, UseFigure, UseMeasure, YearlyConfirmation

from .test_costs import (
    YEAR,
    setup,  # noqa: F401  (the fixture)
)
from .test_occupier_contacts import people  # noqa: F401  (the fixture)


def _client(user):
    client = Client(HTTP_HOST="localhost")
    client.force_login(user)
    return client


def _page(people, who="lee"):  # noqa: F811
    return _client(people[who]).get(f"/occupier/building/{people['building'].pk}/").content.decode()


# Building safety at a glance -----------------------------------------------------------------------------------

def test_safety_summary_shows_status_and_open_actions_read_only(people):  # noqa: F811
    from apps.compliance.models import Action, Certificate, ComplianceType, Requirement

    kind = ComplianceType.objects.filter(name__icontains="fire").first() or ComplianceType.objects.first()
    req = Requirement.objects.create(property=people["building"], kind=kind)
    cert = Certificate.objects.create(requirement=req, issued_on=date.today() - timedelta(days=400),
                                      expires_on=date.today() - timedelta(days=35))
    Action.objects.create(certificate=cert, description="Replace fire door closer", priority="high",
                          due_on=date.today() - timedelta(days=5))
    page = _page(people)
    assert "Building safety at a glance" in page and kind.name in page and "Expired" in page
    assert "Replace fire door closer" in page and "past its due date" in page
    assert "/compliance/" not in page.split("Building safety at a glance")[1].split("</table>")[0]
    assert "Building safety at a glance" in _page(people, "head")  # read-only contacts see it too
    modules = ModuleSettings.load()
    modules.compliance_enabled = False
    modules.save()
    assert "Building safety at a glance" not in _page(people)


# Occupancy counts ----------------------------------------------------------------------------------------------

def test_liaison_records_occupancy_counts_with_places(people):  # noqa: F811
    client = _client(people["lee"])
    url = f"/occupier/building/{people['building'].pk}/count/"
    assert client.get(url).status_code == 200
    room = people["building"].spaces.get(name="A")
    client.post(url, {"occupier": people["housing"].pk, "space": room.pk, "present": "30"})
    client.post(url, {"occupier": people["housing"].pk, "space": "", "present": "40"})
    counts = OccupancyCount.objects.order_by("pk")
    assert [c.present for c in counts] == [30, 40]
    assert counts[0].places == 50 and counts[0].percent() == Decimal("60") and counts[0].from_department
    assert counts[1].space is None and counts[1].places == 50  # Housing's capacity in the building
    summaries = department.count_summaries(people["building"])
    assert {s.label for s in summaries} == {"A, Ground", "Housing: all of its space"}
    assert "Occupancy counts, last four weeks" in _page(people)


def test_counts_are_refused_for_read_only_people_and_bad_figures(people):  # noqa: F811
    url = f"/occupier/building/{people['building'].pk}/count/"
    assert _client(people["head"]).get(url).status_code == 404
    response = _client(people["lee"]).post(url, {"occupier": people["housing"].pk, "present": "-3"})
    assert "There is a problem" in response.content.decode() and not OccupancyCount.objects.exists()


# Public use figures --------------------------------------------------------------------------------------------

def test_public_use_figure_from_a_department_is_checked_by_the_surveyor(people):  # noqa: F811
    measure = UseMeasure.objects.first()
    _client(people["lee"]).post(f"/occupier/building/{people['building'].pk}/public-use/", {
        "occupier": people["housing"].pk, "measure": measure.pk, "period_start": f"{YEAR}-04-01",
        "period_end": f"{YEAR + 1}-03-31", "value": "12,500", "available": ""})
    figure = UseFigure.objects.get()
    assert figure.value == Decimal("12500") and figure.from_department and figure.checked_on is None
    assert list(department.use_to_check(people["sam"])) == [figure]
    sam = _client(people["sam"])
    assert sam.post(f"/space/public-use/{figure.pk}/check/").status_code == 302
    figure.refresh_from_db()
    assert figure.checked_by == people["sam"]
    assert _client(people["nobody"]).get(f"/space/public-use/{figure.pk}/check/").status_code in (403, 404)


# Yearly confirmation -------------------------------------------------------------------------------------------

def test_yearly_confirmation_is_asked_answered_and_dealt_with(people):  # noqa: F811
    lee = _client(people["lee"])
    assert "Confirm for" in lee.get("/occupier/").content.decode()
    assert "Are these details still right" in _page(people)
    lee.post(f"/occupier/building/{people['building'].pk}/confirm/",
             {"occupier": people["housing"].pk, "answer": "changes", "changes": "We moved two teams to the Annex."})
    answer = YearlyConfirmation.objects.get()
    assert answer.needs_action and answer.year_starting == department.current_year()
    assert "Confirm for" not in lee.get("/occupier/").content.decode()
    assert list(department.changes_to_deal_with(people["sam"])) == [answer]
    sam = _client(people["sam"])
    sam.post(f"/space/confirmations/{answer.pk}/", {"reply": "Updated the occupation. Thanks."})
    answer.refresh_from_db()
    assert not answer.needs_action and answer.dealt_with_by == people["sam"]
    assert "Updated the occupation" in _page(people)


def test_a_changes_answer_needs_words_and_only_the_liaison_answers(people):  # noqa: F811
    url = f"/occupier/building/{people['building'].pk}/confirm/"
    _client(people["lee"]).post(url, {"occupier": people["housing"].pk, "answer": "changes", "changes": ""})
    assert not YearlyConfirmation.objects.exists()
    assert _client(people["head"]).post(url, {"occupier": people["housing"].pk, "answer": "correct"}
                                        ).status_code == 404
    assert not YearlyConfirmation.objects.exists()


def test_confirmations_page_lists_outstanding_and_answered(people, make_user):  # noqa: F811
    YearlyConfirmation.objects.create(occupier=people["housing"], building=people["building"],
                                      year_starting=department.current_year(), answer="correct",
                                      confirmed_by=people["lee"])
    admin = make_user("ann", "Administrators")
    page = _client(admin).get("/space/confirmations/").content.decode()
    assert "Confirmed" in page and "Civic Centre" in page and "1 confirmed or dealt with" in page


def test_reminders_go_once_a_year_to_liaisons_with_answers_due(people):  # noqa: F811
    people["lee"].email = "lee@example.org"
    people["lee"].save()
    assert department.send_reminders("https://phaema.example") == 1
    assert mail.outbox[0].to == ["lee@example.org"] and "Civic Centre" in mail.outbox[0].body
    assert "https://phaema.example/occupier/" in mail.outbox[0].body
    assert department.send_reminders("https://phaema.example") == 0  # once a year
    assert Heartbeat.last(f"confirmation-reminder-{department.current_year()}")


# Costs to the department ---------------------------------------------------------------------------------------

def test_costs_are_shown_only_when_the_council_switches_them_on(people):  # noqa: F811
    assert "share of the building's costs" not in _page(people)
    modules = ModuleSettings.load()
    modules.department_costs_visible = True
    modules.save()
    page = _page(people)
    assert "share of the building&#x27;s costs" in page or "share of the building's costs" in page
    section = page.split("costs, ")[1]
    # Housing holds 562.5 m² of 1,000: £56,250 running costs, £112,500 with notional rent (from test_costs)
    assert "£56,250" in section and "£112,500" in section
    assert "NHS clinic" not in section.split("</table>")[0]
    assert "does not charge departments" in page
    modules.space_costing_enabled = False
    modules.save()
    assert "share of the building" not in _page(people)


def test_department_cost_per_square_metre_with_and_without_notional_rent(people):  # noqa: F811
    modules = ModuleSettings.load()
    modules.department_costs_visible = True
    modules.save()
    found = department.costs_for(people["lee"], people["building"], YEAR)
    (share,) = found["shares"]
    assert share.cash_per_sqm == Decimal("100.00") and share.share.per_sqm == Decimal("200.00")
    assert share.cash_per_person == Decimal("938") and share.share.per_person == Decimal("1875")


@pytest.mark.parametrize("path", ["count", "public-use", "confirm"])
def test_new_pages_are_closed_to_people_not_named(people, path):  # noqa: F811
    assert _client(people["nobody"]).get(f"/occupier/building/{people['building'].pk}/{path}/").status_code \
        in (403, 404)
