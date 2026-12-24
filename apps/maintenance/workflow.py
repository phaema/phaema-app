# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reactive and planned jobs: opening, works orders, approval, completion and who pays."""
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils import timezone

from apps.core.levels import can_approve_order, order_limit
from apps.core.models import ModuleSettings, supervisor_of
from apps.core.roles import ADMINISTRATORS, is_administrator, manages

from . import responsibility
from .models import Job, PlannedTask, Responsibility


def can_work(user, job):
    return is_administrator(user) or manages(user, job.property) or (job.owner_id and job.owner_id == user.pk)


def open_job(prop, title, user=None, **fields):
    job = Job(property=prop, title=title, **fields)
    who, why, lease = responsibility.decide(prop, job.category)
    if "responsibility" not in fields:
        job.responsibility, job.responsibility_reason = who, why
    job.lease = job.lease or lease
    job.owner = job.owner or prop.managing_surveyor or user
    if not job.target_date:
        job.set_target()
    job.save()
    return job


# ------------------------------------------------------------------ works orders and approval

def order_amount(job):
    """What the approval limit is compared with: the final cost once it is known, until then the estimate."""
    return job.cost or Decimal("0")


def needs_order_approval(job, user=None):
    """Whether the job costs more than this person may order, more than someone with a higher limit has already
    ordered, and more than the supervisor has approved. An approval covers the amount approved, so a higher estimate
    or final cost needs approving again."""
    amount = order_amount(job)
    if amount <= order_limit(user) or (job.ordered_amount is not None and amount <= job.ordered_amount):
        return False
    return not (job.approval_status == "approved" and job.approved_amount is not None
                and amount <= job.approved_amount)


def _within_limit(job, user):
    """Note (not saved here) an amount this person may commit by themselves, so that it holds for colleagues with a
    lower limit."""
    amount = order_amount(job)
    if amount <= order_limit(user):
        job.ordered_amount = max(amount, job.ordered_amount or 0)


def amount_changed(job, user=None):
    """After changing the estimate or final cost (not saved here): a request still waiting was for another amount,
    and an approval does not cover more than was approved."""
    if job.ordered_on and user is not None:  # not a cost the contractor sent
        _within_limit(job, user)
    if job.approval_status == "pending" or (job.approval_status == "approved" and needs_order_approval(job, user)):
        job.approval_status = ""


def contractor_changed(job):
    """After choosing a different contractor (not saved here): the first firm's answer does not stand for the new
    one, the order must be approved again where it needs approval, and a new works order must be issued before the
    new firm sees the job."""
    job.approval_status, job.approved_amount, job.ordered_amount = "", None, None
    if job.status == Job.Status.CANCELLED:
        job.ordered_on = None  # reopening it starts again from "reported"
    if job.is_open:
        job.contractor_response, job.contractor_response_at, job.attend_on = "", None, None
        if job.status == Job.Status.ORDERED:
            job.status, job.ordered_on = Job.Status.REPORTED, None


def approver_for(job, user):
    """Who is asked to approve this order: the first person up this one's line of supervisors who may approve the
    amount and does not own the job. None when nobody in the line may: then any administrator can."""
    amount, seen, person = order_amount(job), {user.pk}, supervisor_of(user)
    while person is not None and person.pk not in seen:
        if person.pk != job.owner_id and can_approve_order(person, amount):
            return person
        seen.add(person.pk)
        person = supervisor_of(person)
    return None


def administrators():
    return get_user_model().objects.filter(is_active=True).filter(
        Q(groups__name=ADMINISTRATORS) | Q(is_superuser=True)).distinct()


def waiting_for(user):
    """Orders waiting for this person: those they were asked about and, for administrators, those that nobody in the
    line of supervisors may approve."""
    asked = Q(approver=user)
    if is_administrator(user):
        asked |= Q(approver__isnull=True)
    return Job.objects.filter(asked, approval_status="pending").exclude(owner=user).exclude(approval_requested_by=user)


def request_order_approval(job, user):
    supervisor = supervisor_of(user)
    if supervisor is None:
        raise ValueError("You have no supervisor in PHAEMA to approve this order. Ask an administrator to set one.")
    if supervisor.pk == user.pk:
        raise ValueError("You cannot approve your own order.")
    from apps.core.access import can_use

    approver = approver_for(job, user)
    if approver is None:
        others = administrators().exclude(pk__in=[pk for pk in (user.pk, job.owner_id) if pk])
        if not others.exists():
            raise ValueError("Nobody in PHAEMA can approve an order of this amount. Ask an administrator to raise the "
                             "amount on a surveyor level.")
    elif not can_use(approver, "maintenance"):
        raise ValueError(f"{approver.get_full_name() or approver.username}, who would approve this, cannot open maintenance in "
                         "PHAEMA. Ask an administrator to add them to an access area that includes it.")
    if not needs_order_approval(job, user):
        raise ValueError("This order does not need approval.")
    job.approval_status, job.approver, job.approval_comments = "pending", approver, ""
    job.approval_requested_by = user
    job.save(update_fields=["approval_status", "approver", "approval_comments", "approval_requested_by",
                            "updated_at"])
    for person in [approver] if approver else others:
        _email(person, f"Works order to approve: {job.reference}", "maintenance/email/approve_order.txt", job)


def can_approve(user, job):
    """The approver, if the amount is within what they may approve, or an administrator, but never the job's owner or
    the person who asked."""
    if job.approval_status != "pending" or user.pk in (job.owner_id, job.approval_requested_by_id):
        return False
    return is_administrator(user) or (user.pk == job.approver_id and can_approve_order(user, order_amount(job)))


def decide_order(job, user, approve, comments=""):
    job.approval_status = "approved" if approve else "returned"
    job.approved_by, job.approved_at, job.approval_comments = user, timezone.now(), comments.strip()
    if approve:
        job.approved_amount = order_amount(job)
    job.save(update_fields=["approval_status", "approved_by", "approved_at", "approval_comments", "approved_amount",
                            "updated_at"])
    if job.owner:
        _email(job.owner, f"Works order {'approved' if approve else 'returned'}: {job.reference}",
               "maintenance/email/order_decided.txt", job)


def issue_order(job, email_contractor=True, on=None, user=None):
    if job.contractor is None:
        raise ValueError("Choose the contractor first.")
    if order_amount(job) < 0:
        raise ValueError("The estimate cannot be less than zero.")
    if not job.estimate and job.priority != Job.Priority.EMERGENCY:
        raise ValueError("Enter an estimate first. Only emergencies can be ordered without one.")
    if needs_order_approval(job, user):
        limit = order_limit(user)
        raise ValueError(f"Orders over £{limit:,.0f} need your supervisor's approval first." if limit else
                         "Your orders need your supervisor's approval first.")
    _within_limit(job, user)
    job.status, job.ordered_on = Job.Status.ORDERED, on or date.today()
    job.contractor_response, job.contractor_response_at, job.attend_on = "", None, None  # a new order: a new answer
    job.save(update_fields=["status", "ordered_on", "ordered_amount", "contractor_response", "contractor_response_at", "attend_on",
                            "updated_at"])
    if email_contractor and job.contractor.email:
        from . import contractor_portal

        portal = (contractor_portal.portal_url() if contractor_portal.enabled()
                  and job.contractor.portal_accounts.filter(active=True).exists() else "")
        body = render_to_string("maintenance/email/works_order.txt", {"job": job, "settings": ModuleSettings.load(),
                                                                      "portal_url": portal})
        send_mail(f"Works order {job.reference}: {job.title}", body, settings.DEFAULT_FROM_EMAIL,
                  [job.contractor.email], fail_silently=True)
        return True
    return False


def complete(job, on, cost=None, notes="", invoice="", user=None):
    job.status, job.completed_on = Job.Status.COMPLETED, on
    if cost is not None:
        job.actual_cost = cost
        amount_changed(job, user)
    job.completion_notes, job.invoice_reference = notes.strip() or job.completion_notes, invoice.strip()
    job.save()
    if job.planned_task_id:
        task = job.planned_task
        if not task.last_done or on > task.last_done:
            task.record_done(on)


def reopen(job, user=None):
    """Undo closing or cancelling. A closed job goes back to "completed". A cancelled one goes back to "ordered" only
    if its works order still stands: the same firm, and nothing waiting for approval."""
    if job.status == Job.Status.CLOSED and job.completed_on:
        job.status = Job.Status.COMPLETED
    elif job.status in (Job.Status.CLOSED, Job.Status.CANCELLED):
        if job.ordered_on and job.contractor_id and not needs_order_approval(job, user):
            job.status = Job.Status.ORDERED
        else:
            job.status, job.ordered_on = Job.Status.REPORTED, None
    job.save(update_fields=["status", "ordered_on", "updated_at"])


# ------------------------------------------------------------------ who pays

@transaction.atomic
def raise_recharge(job, issue_date=None, user=None):
    """Charge the cost of the repair to the tenant's rent account."""
    from apps.ledger.billing import _number, settings_row
    from apps.ledger.models import Charge

    # Locked, so that two people pressing the button at once raise one charge.
    if Job.objects.select_for_update().values_list("recharge_id", flat=True).get(pk=job.pk):
        return None
    if not job.lease_id or not job.actual_cost or job.actual_cost < 0 or needs_order_approval(job, user):
        return None
    if not responsibility.covers(job.lease, job.property):
        return None
    issue_date = issue_date or date.today()
    rate = settings_row().vat_rate if job.lease.vat_chargeable else Decimal("0")
    net, vat, gross = Charge.amounts(job.actual_cost, rate)
    charge = Charge(lease=job.lease, kind=Charge.Kind.OTHER, issue_date=issue_date,
                    due_date=issue_date + timedelta(days=30), net=net, vat_rate=rate, vat=vat, gross=gross,
                    description=f"Repair recharge {job.reference}: {job.title}"[:200])
    _number([charge])
    charge.save()
    job.recharge = charge
    job.save(update_fields=["recharge", "updated_at"])
    return charge


def service_charge_years(job):
    """The service charge years this job's cost can go to: those covering its property and the date the work was
    done, and not yet reconciled."""
    from apps.servicecharges.models import ScheduleYear

    when = job.completed_on or date.today()
    ids = [job.property_id] + [a.pk for a in job.property.ancestors()]
    return (ScheduleYear.objects.filter(schedule__properties__in=ids, start__lte=when, end__gte=when)
            .exclude(status=ScheduleYear.Status.RECONCILED)
            .select_related("schedule").distinct())


@transaction.atomic
def add_to_service_charge(job, year, heading, user=None):
    from apps.servicecharges.models import Expenditure

    # Locked, so that the cost is added once, and not to a year being reconciled at the same moment.
    if Job.objects.select_for_update().values_list("expenditure_id", flat=True).get(pk=job.pk):
        return None
    type(year).objects.select_for_update().get(pk=year.pk)
    if (not job.actual_cost or job.actual_cost < 0 or needs_order_approval(job, user)
            or not service_charge_years(job).filter(pk=year.pk).exists()):
        return None
    item = Expenditure.objects.create(
        year=year, heading=heading, spent_on=job.completed_on or date.today(),
        supplier=str(job.contractor or "")[:150], description=f"{job.reference}: {job.title}"[:200],
        invoice_reference=job.invoice_reference, amount=job.actual_cost)
    job.expenditure = item
    job.save(update_fields=["expenditure", "updated_at"])
    return item


# ------------------------------------------------------------------ planned maintenance

@transaction.atomic
def auto_raise(today=None):
    """Raise jobs for planned tasks coming due. Returns how many were raised."""
    today = today or date.today()
    raised = 0
    for task in PlannedTask.objects.filter(active=True, raise_days_before__isnull=False).select_related("property"):
        if task.next_due - timedelta(days=task.raise_days_before) > today:
            continue
        if task.jobs.filter(status__in=Job.OPEN).exists():
            continue
        if task.jobs.filter(completed_on__gte=task.next_due - timedelta(days=task.raise_days_before)).exists():
            continue
        raise_for_task(task)
        raised += 1
    return raised


def raise_for_task(task, user=None):
    return open_job(task.property, task.title, user=user, planned_task=task, component=task.component,
                    category=task.category, priority=Job.Priority.PLANNED, how_reported=Job.Reported.PLANNED,
                    target_date=task.next_due, contractor=task.contractor, estimate=task.estimated_cost,
                    description=task.regulation and f"Law or standard: {task.regulation}" or "")


def summary(user=None, today=None):
    today = today or date.today()
    open_jobs = Job.objects.filter(status__in=Job.OPEN)
    tasks = PlannedTask.objects.filter(active=True)
    return {
        "open": open_jobs.count(),
        "emergency": open_jobs.filter(priority="emergency").count(),
        "past_target": open_jobs.filter(target_date__lt=today).count(),
        "mine": open_jobs.filter(owner=user).count() if user else 0,
        "to_approve": waiting_for(user).count() if user else 0,
        "tasks_overdue": tasks.filter(next_due__lt=today).count(),
        "statutory_overdue": tasks.filter(next_due__lt=today, statutory=True).count(),
        "tasks_due_30": tasks.filter(next_due__gte=today, next_due__lte=today + timedelta(days=30)).count(),
        "to_recharge": Job.objects.filter(status="completed", responsibility=Responsibility.RECHARGE,
                                          recharge__isnull=True).count(),
    }


def _email(user, subject, template, job):
    if not user or not user.email:
        return
    body = render_to_string(template, {"job": job, "user": user,
                                       "base_url": getattr(settings, "PHAEMA_BASE_URL", "").rstrip("/")})
    send_mail(f"PHAEMA: {subject}", body, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)
