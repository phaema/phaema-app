# SPDX-License-Identifier: AGPL-3.0-or-later
"""The approval limit on works orders cannot be avoided, and a job's cost goes only where it belongs."""
from datetime import date
from decimal import Decimal

import pytest
from django.db import connection

from apps.core.models import StaffProfile
from apps.maintenance import workflow
from apps.maintenance.models import Job
from apps.maintenance.test_maintenance import setup  # noqa: F401 - the same council, contractor and lease


@pytest.fixture
def head(make_user, setup):  # noqa: F811
    head = make_user("head", "Surveyors", email="head@example.org")
    StaffProfile.objects.create(user=setup["surveyor"], supervisor=head)
    return head


def _job(setup, **fields):  # noqa: F811
    fields = {"category": "roof", "contractor": setup["contractor"], **fields}
    return workflow.open_job(setup["building"], "New roof", **fields)


def _post(client, user, job, **data):
    client.force_login(user)
    response = client.post(job.get_absolute_url(), data)
    job.refresh_from_db()
    return response


def test_an_order_needs_an_estimate_unless_it_is_an_emergency(client, setup, head):  # noqa: F811
    job = _job(setup)
    _post(client, setup["surveyor"], job, action="issue_order")
    assert job.status == "reported"
    assert "Enter an estimate" in client.get(job.get_absolute_url()).content.decode()
    urgent = _job(setup, priority="emergency")
    _post(client, setup["surveyor"], urgent, action="issue_order")
    assert urgent.status == "ordered"


def test_an_approval_covers_only_the_amount_approved(client, setup, head):  # noqa: F811
    surveyor, job = setup["surveyor"], _job(setup, estimate=Decimal("9000"))
    _post(client, surveyor, job, action="request_approval")
    _post(client, head, job, action="approve", amount="9000.00")
    assert job.approval_status == "approved" and job.approved_amount == Decimal("9000")
    _post(client, surveyor, job, action="issue_order")
    _post(client, surveyor, job, action="order_details", contractor=setup["contractor"].pk, estimate="8000")
    assert job.approval_status == "approved"  # less than approved
    _post(client, surveyor, job, action="order_details", contractor=setup["contractor"].pk, estimate="9500")
    assert job.approval_status == "" and job.status == "ordered"  # the work carries on, the money is asked about
    assert "after the order was issued" in client.get(job.get_absolute_url()).content.decode()
    _post(client, surveyor, job, action="request_approval")
    assert job.approval_status == "pending"


def test_a_final_cost_over_the_limit_is_approved_before_closing(client, setup, head):  # noqa: F811
    surveyor, job = setup["surveyor"], _job(setup, estimate=Decimal("400"))
    _post(client, surveyor, job, action="issue_order")
    _post(client, surveyor, job, action="complete", date="2026-12-01", cost="90000")
    assert job.status == "completed"
    _post(client, surveyor, job, action="close")
    assert job.status == "completed"
    _post(client, surveyor, job, action="request_approval")
    _post(client, head, job, action="approve")
    _post(client, surveyor, job, action="close")
    assert job.status == "closed" and job.approved_amount == Decimal("90000")


def test_changing_the_estimate_withdraws_a_waiting_request(client, setup, head):  # noqa: F811
    surveyor, job = setup["surveyor"], _job(setup, estimate=Decimal("6000"))
    _post(client, surveyor, job, action="request_approval")
    _post(client, surveyor, job, action="order_details", contractor=setup["contractor"].pk, estimate="60000")
    assert job.approval_status == ""
    _post(client, surveyor, job, action="request_approval")
    _post(client, head, job, action="approve", amount="6000.00")  # a page opened before the change
    assert job.approval_status == "pending"


def test_nobody_approves_an_order_they_asked_for(client, make_user, setup, head):  # noqa: F811
    admin = make_user("admin", "Administrators")
    StaffProfile.objects.create(user=admin, supervisor=head)
    job = _job(setup, estimate=Decimal("9000"))
    assert job.owner == setup["surveyor"]
    _post(client, admin, job, action="request_approval")
    assert job.approval_requested_by == admin
    assert _post(client, admin, job, action="approve").status_code == 403
    assert job.approval_status == "pending"


def test_manage_data_does_not_change_status_or_money(client, make_user, setup):  # noqa: F811
    job = _job(setup, estimate=Decimal("9000"))
    client.force_login(make_user("admin", "Administrators"))
    form = client.get(f"/admin/maintenance/job/{job.pk}/change/").context["adminform"].form
    assert "title" in form.fields
    assert not {"status", "estimate", "ordered_on", "actual_cost", "completed_on", "approved_amount"} & set(form.fields)
    form = client.get("/admin/maintenance/job/add/").context["adminform"].form
    assert "estimate" in form.fields and "status" not in form.fields


def test_service_charge_year_must_cover_the_job(client, setup):  # noqa: F811
    from apps.core.models import ModuleSettings
    from apps.properties.models import Property
    from apps.servicecharges.models import CostHeading, Expenditure, Schedule, ScheduleYear

    ModuleSettings.objects.update(service_charges_enabled=True)
    elsewhere = Property.objects.create(reference="B2", name="Other", property_type="building")

    def year(prop, **fields):
        schedule = Schedule.objects.create(name=prop.name)
        schedule.properties.add(prop)
        return ScheduleYear.objects.create(schedule=schedule, start=date(2026, 4, 1), end=date(2027, 3, 31), **fields)

    other, closed, right = year(elsewhere), year(setup["building"], status="reconciled"), year(setup["building"])
    job = _job(setup, responsibility="service")
    workflow.complete(job, date(2026, 11, 3), Decimal("500"))
    for y in (other, closed):
        _post(client, setup["surveyor"], job, action="service_charge", year=y.pk, heading=CostHeading.objects.first().pk)
        assert not Expenditure.objects.exists()
    _post(client, setup["surveyor"], job, action="service_charge", year=right.pk, heading=CostHeading.objects.first().pk)
    assert Expenditure.objects.get().year == right


def test_a_recharge_is_raised_inside_a_transaction(monkeypatch, setup):  # noqa: F811
    """Numbering a charge locks a row, which fails outside a transaction. Tests run inside one, so check for the
    function's own."""
    from apps.ledger import billing

    depth, seen, number = len(connection.savepoint_ids), [], billing._number
    monkeypatch.setattr(billing, "_number", lambda charges: seen.append(len(connection.savepoint_ids)) or number(charges))
    job = _job(setup, lease=setup["lease"])
    workflow.complete(job, date(2026, 11, 3), Decimal("500"))
    assert workflow.raise_recharge(job) and seen == [depth + 1]
    assert workflow.raise_recharge(Job.objects.get(pk=job.pk)) is None


def test_reopening_does_not_skip_the_limit_or_the_works_order(client, setup, head):  # noqa: F811
    from apps.maintenance.models import Contractor

    surveyor, other = setup["surveyor"], Contractor.objects.create(name="Other firm")

    def cancelled():
        job = _job(setup, estimate=Decimal("100"))
        _post(client, surveyor, job, action="issue_order")
        _post(client, surveyor, job, action="cancel", reason="No longer needed")
        return job

    job = cancelled()
    _post(client, surveyor, job, action="reopen")
    assert job.status == "ordered"  # the same order
    job = cancelled()
    _post(client, surveyor, job, action="order_details", contractor=other.pk, estimate="100")
    _post(client, surveyor, job, action="reopen")
    assert job.status == "reported" and job.ordered_on is None  # another firm needs its own order
    job = cancelled()
    _post(client, surveyor, job, action="order_details", contractor=setup["contractor"].pk, estimate="90000")
    _post(client, surveyor, job, action="reopen")
    assert job.status == "reported"
    _post(client, surveyor, job, action="issue_order")
    assert job.status == "reported"  # needs approval


def test_a_completed_job_is_closed_not_cancelled_and_reopens_as_completed(client, setup, head):  # noqa: F811
    job = _job(setup, estimate=Decimal("100"))
    _post(client, setup["surveyor"], job, action="complete", cost="90")
    _post(client, setup["surveyor"], job, action="cancel", reason="No longer needed")
    assert job.status == "completed"
    _post(client, setup["surveyor"], job, action="close")
    _post(client, setup["surveyor"], job, action="complete", cost="90000")
    assert job.status == "closed" and job.actual_cost == Decimal("90")
    _post(client, setup["surveyor"], job, action="reopen")
    assert job.status == "completed"


def test_a_recharge_needs_the_cost_approved_and_the_right_tenant(client, setup, head):  # noqa: F811
    from apps.core.models import ModuleSettings
    from apps.leases.models import Lease
    from apps.ledger.models import Charge
    from apps.properties.models import Property

    ModuleSettings.objects.update(rent_ledger_enabled=True)
    surveyor = setup["surveyor"]
    job = _job(setup, lease=setup["lease"], responsibility="recharge")
    _post(client, surveyor, job, action="complete", cost="90000")
    page = client.get(job.get_absolute_url()).content.decode()
    assert "Recharge the cost to" not in page and "before it can be recharged" in page
    _post(client, surveyor, job, action="recharge")
    assert not Charge.objects.exists()
    _post(client, surveyor, job, action="request_approval")
    _post(client, head, job, action="approve")
    elsewhere = Property.objects.create(reference="Z9", name="Elsewhere", property_type="building")
    stranger = Lease.objects.create(reference="L-Z9", agreement_type="lease", counterparty=setup["lease"].counterparty,
                                    direction="out", term_start=date(2024, 1, 1))
    stranger.properties.add(elsewhere)
    Job.objects.filter(pk=job.pk).update(lease=stranger)
    _post(client, surveyor, job, action="recharge")
    assert not Charge.objects.exists()
    Job.objects.filter(pk=job.pk).update(lease=setup["lease"])
    _post(client, surveyor, job, action="recharge")
    assert Charge.objects.get().lease == setup["lease"]


def test_manage_data_refuses_an_agreement_for_another_property(client, setup):  # noqa: F811
    from apps.maintenance.admin import JobForm
    from apps.properties.models import Property

    job = _job(setup)
    client.force_login(setup["surveyor"])
    form = client.get(f"/admin/maintenance/job/{job.pk}/change/").context["adminform"].form
    assert isinstance(form, JobForm)
    elsewhere = Property.objects.create(reference="Z9", name="Elsewhere", property_type="building")
    for prop, fine in ((setup["building"], True), (elsewhere, False)):
        data = {k: ("" if v is None else v) for k, v in form.initial.items()} | {"lease": setup["lease"].pk,
                                                                                "property": prop.pk}
        bound = type(form)(data, instance=Job.objects.get(pk=job.pk))
        bound.is_valid()
        assert ("lease" not in bound.errors) == fine


@pytest.mark.parametrize("amount", ["-5", "-0.01", "NaN", "Infinity", "about 200", "99999999999999"])
def test_an_amount_that_is_not_one_is_refused(client, setup, head, amount):  # noqa: F811
    """A cost below zero would pass every limit, and recharging it would credit the tenant."""
    surveyor, job = setup["surveyor"], _job(setup, estimate=Decimal("400"))
    _post(client, surveyor, job, action="order_details", contractor=setup["contractor"].pk, estimate=amount)
    assert job.estimate == Decimal("400")
    assert "cannot be less than zero" in client.get(job.get_absolute_url()).content.decode()
    _post(client, surveyor, job, action="complete", date="2026-12-01", cost=amount)
    assert job.status == "reported" and job.actual_cost is None


def test_an_old_cost_below_zero_orders_and_charges_nothing(setup):  # noqa: F811
    job = _job(setup, estimate=Decimal("-5"))
    with pytest.raises(ValueError, match="less than zero"):
        workflow.issue_order(job, user=setup["surveyor"])
    job.status, job.actual_cost, job.lease = "completed", Decimal("-5000"), setup["lease"]
    job.save()
    assert workflow.raise_recharge(job) is None and job.recharge is None
