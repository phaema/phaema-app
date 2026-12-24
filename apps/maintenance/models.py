# SPDX-License-Identifier: AGPL-3.0-or-later
"""Maintenance: contractors and contracts, the component register, planned maintenance and reactive jobs."""
import builtins
import uuid
from datetime import date

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import Max
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.cases.models import validate_case_file
from apps.core.dates import add_months, add_working_days
from apps.core.files import process_image, validate_image, validate_pdf
from apps.core.models import TimeStampedModel
from apps.leases.models import Lease
from apps.properties.models import Property


class Category(models.TextChoices):
    STRUCTURE = "structure", _("Structure and frame")
    ROOF = "roof", _("Roof")
    EXTERNAL = "external", _("External walls, windows and doors")
    INTERNAL = "internal", _("Internal finishes and fittings")
    MECHANICAL = "mechanical", _("Heating, ventilation and plumbing")
    ELECTRICAL = "electrical", _("Electrical and lighting")
    FIRE = "fire", _("Fire safety systems")
    LIFT = "lift", _("Lifts and access equipment")
    EXTERNAL_WORKS = "ext_works", _("External works and drainage")
    OTHER = "other", _("Other")


class Responsibility(models.TextChoices):
    LANDLORD = "landlord", _("Council's cost")
    SERVICE_CHARGE = "service", _("Council, recovered through the service charge")
    RECHARGE = "recharge", _("Council, recharged to the tenant")
    TENANT = "tenant", _("Tenant's responsibility")


class Contractor(TimeStampedModel):
    name = models.CharField(_("name"), max_length=200)
    company_number = models.CharField(_("company number"), max_length=10, blank=True)
    trades = models.CharField(_("trades"), max_length=200, blank=True, help_text=_("For example roofing, electrical."))
    contact_name = models.CharField(_("contact name"), max_length=150, blank=True)
    email = models.EmailField(_("email"), blank=True, help_text=_("Works orders are sent here."))
    phone = models.CharField(_("phone"), max_length=30, blank=True)
    emergency_phone = models.CharField(_("out of hours phone"), max_length=30, blank=True)
    address = models.TextField(_("address"), blank=True)
    approved = models.BooleanField(_("on the approved list"), default=True)
    insurer = models.CharField(_("insurer"), max_length=150, blank=True)
    public_liability = models.DecimalField(_("public liability cover (£)"), max_digits=12, decimal_places=0,
                                           null=True, blank=True)
    insurance_expires = models.DateField(_("insurance expires"), null=True, blank=True)
    accreditations = models.TextField(_("accreditations"), blank=True,
                                      help_text=_("For example CHAS, Constructionline, Gas Safe or NICEIC numbers."))
    finance_supplier_ref = models.CharField(_("finance supplier reference"), max_length=40, blank=True)
    notes = models.TextField(_("notes"), blank=True)
    active = models.BooleanField(_("active"), default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("maintenance:contractor", args=[self.pk])

    def insurance_ok(self, on=None):
        return bool(self.insurance_expires and self.insurance_expires >= (on or date.today()))


class Contract(TimeStampedModel):
    contractor = models.ForeignKey(Contractor, on_delete=models.PROTECT, related_name="contracts",
                                   verbose_name=_("contractor"))
    title = models.CharField(_("title"), max_length=200, help_text=_("For example \"Fire alarm servicing, all sites\"."))
    reference = models.CharField(_("contract reference"), max_length=60, blank=True)
    properties = models.ManyToManyField(Property, blank=True, related_name="contracts", verbose_name=_("properties"))
    starts = models.DateField(_("starts"))
    ends = models.DateField(_("ends"), null=True, blank=True)
    annual_value = models.DecimalField(_("annual value (£)"), max_digits=12, decimal_places=2, null=True, blank=True)
    last_tested = models.DateField(
        _("last tendered or benchmarked"), null=True, blank=True,
        help_text=_("The RICS service charge standard expects contracts to be re-tendered or benchmarked at "
                    "least every three years. Blank means the start date."))
    retender_years = models.PositiveSmallIntegerField(_("re-tender or benchmark every (years)"), default=3)
    service_charge = models.BooleanField(_("recovered through a service charge"), default=False)
    retender_due = models.DateField(_("re-tender or benchmark by"), editable=False, null=True)
    notes = models.TextField(_("notes"), blank=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return f"{self.title} ({self.contractor})"

    def get_absolute_url(self):
        return reverse("maintenance:contracts") + f"#contract-{self.pk}"

    def save(self, *args, **kwargs):
        self.retender_due = add_months(self.last_tested or self.starts, 12 * self.retender_years)
        super().save(*args, **kwargs)


class Component(TimeStampedModel):
    class Condition(models.TextChoices):
        A = "A", _("A: good, performing as intended")
        B = "B", _("B: satisfactory, minor deterioration")
        C = "C", _("C: poor, major repair or replacement soon")
        D = "D", _("D: bad, life expired or serious risk")

    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="components",
                                 verbose_name=_("property"))
    name = models.CharField(_("name"), max_length=150, help_text=_("For example \"Gas boiler 1\" or \"Main roof\"."))
    category = models.CharField(_("category"), max_length=12, choices=Category.choices)
    location = models.CharField(_("location"), max_length=150, blank=True)
    uniclass = models.CharField(_("Uniclass 2015 code"), max_length=30, blank=True,
                                help_text=_("For example Ss_60_40_36 for boilers."))
    nrm3 = models.CharField(_("NRM3 element"), max_length=30, blank=True, help_text=_("For example 2.2 for roof."))
    quantity = models.DecimalField(_("quantity"), max_digits=10, decimal_places=2, null=True, blank=True)
    unit = models.CharField(_("unit"), max_length=10, blank=True, help_text=_("m², m, nr"))
    installed_year = models.PositiveSmallIntegerField(_("installed (year)"), null=True, blank=True)
    life_years = models.PositiveSmallIntegerField(_("expected life (years)"), null=True, blank=True)
    condition = models.CharField(_("condition"), max_length=1, choices=Condition.choices, blank=True)
    condition_on = models.DateField(_("condition assessed"), null=True, blank=True)
    replacement_cost = models.DecimalField(_("replacement cost (£)"), max_digits=12, decimal_places=0,
                                           null=True, blank=True, validators=[MinValueValidator(0)])
    capital = models.BooleanField(_("replacement is capital spending"), default=True)
    notes = models.TextField(_("notes"), blank=True)

    class Meta:
        ordering = ["property__reference", "category", "name"]

    def __str__(self):
        return f"{self.name}, {self.property.reference}"

    def get_absolute_url(self):
        return reverse("maintenance:property", args=[self.property_id]) + f"#component-{self.pk}"

    @builtins.property
    def replace_year(self):
        if self.installed_year and self.life_years:
            return self.installed_year + self.life_years
        return None

    def remaining_life(self, year=None):
        if self.replace_year is None:
            return None
        return self.replace_year - (year or date.today().year)


class PlannedTask(TimeStampedModel):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="planned_tasks",
                                 verbose_name=_("property"))
    component = models.ForeignKey(Component, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name="planned_tasks", verbose_name=_("component"))
    title = models.CharField(_("task"), max_length=200)
    category = models.CharField(_("category"), max_length=12, choices=Category.choices, default=Category.OTHER)
    frequency_months = models.PositiveSmallIntegerField(_("every (months)"))
    statutory = models.BooleanField(_("statutory"), default=False,
                                    help_text=_("Required by law: an overdue task shows red everywhere."))
    regulation = models.CharField(_("law or standard"), max_length=200, blank=True)
    contractor = models.ForeignKey(Contractor, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="planned_tasks", verbose_name=_("contractor"))
    contract = models.ForeignKey(Contract, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="planned_tasks", verbose_name=_("contract"))
    last_done = models.DateField(_("last done"), null=True, blank=True)
    next_due = models.DateField(_("next due"))
    estimated_cost = models.DecimalField(_("estimated cost each time (£)"), max_digits=10, decimal_places=2,
                                         null=True, blank=True, validators=[MinValueValidator(0)])
    raise_days_before = models.PositiveSmallIntegerField(
        _("raise a job (days before due)"), null=True, blank=True, default=28,
        help_text=_("PHAEMA raises a job for the contractor this many days ahead. Blank to raise jobs by hand."))
    notes = models.TextField(_("notes"), blank=True)
    active = models.BooleanField(_("active"), default=True)

    class Meta:
        ordering = ["next_due", "title"]
        verbose_name = _("planned maintenance task")

    def __str__(self):
        return f"{self.title}, {self.property.reference}"

    def get_absolute_url(self):
        return reverse("maintenance:property", args=[self.property_id]) + f"#task-{self.pk}"

    def record_done(self, on):
        self.last_done = on
        self.next_due = add_months(on, self.frequency_months)
        self.save(update_fields=["last_done", "next_due", "updated_at"])

    def rag(self, today=None):
        today = today or date.today()
        if self.next_due < today:
            return ("red", _("Overdue"))
        if (self.next_due - today).days <= 30:
            return ("orange", _("Due soon"))
        return ("green", _("Planned"))


class Job(TimeStampedModel):
    class Priority(models.TextChoices):
        EMERGENCY = "emergency", _("Emergency: make safe within 24 hours")
        URGENT = "urgent", _("Urgent: within 5 working days")
        ROUTINE = "routine", _("Routine: within 20 working days")
        PLANNED = "planned", _("Planned")

    class Status(models.TextChoices):
        REPORTED = "reported", _("Reported")
        ORDERED = "ordered", _("Ordered")
        COMPLETED = "completed", _("Completed")
        CLOSED = "closed", _("Closed")
        CANCELLED = "cancelled", _("Cancelled")

    class Reported(models.TextChoices):
        PHONE = "phone", _("Phone")
        EMAIL = "email", _("Email")
        ONLINE = "online", _("Online form or CRM")
        TENANT = "tenant", _("Tenant")
        INSPECTION = "inspection", _("Inspection")
        PLANNED = "planned", _("Planned maintenance")

    PRIORITY_WORKING_DAYS = {"emergency": None, "urgent": 5, "routine": 20}
    OPEN = ("reported", "ordered")

    project = models.ForeignKey("projects.Project", on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="jobs", verbose_name=_("project"))
    year = models.PositiveSmallIntegerField(editable=False)
    number = models.PositiveIntegerField(editable=False)
    property = models.ForeignKey(Property, on_delete=models.PROTECT, related_name="jobs", verbose_name=_("property"))
    component = models.ForeignKey(Component, on_delete=models.SET_NULL, null=True, blank=True, related_name="jobs",
                                  verbose_name=_("component"))
    planned_task = models.ForeignKey(PlannedTask, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="jobs", verbose_name=_("planned task"))
    lease = models.ForeignKey(Lease, on_delete=models.SET_NULL, null=True, blank=True, related_name="jobs",
                              verbose_name=_("agreement"))
    case = models.ForeignKey("cases.Case", on_delete=models.SET_NULL, null=True, blank=True, related_name="jobs",
                             verbose_name=_("case"))
    title = models.CharField(_("what needs doing"), max_length=200)
    description = models.TextField(_("details"), blank=True)
    category = models.CharField(_("category"), max_length=12, choices=Category.choices, default=Category.OTHER)
    reported_by = models.CharField(_("reported by"), max_length=150, blank=True)
    how_reported = models.CharField(_("how reported"), max_length=10, choices=Reported.choices, default=Reported.PHONE)
    reported_on = models.DateField(_("reported"), default=date.today)
    priority = models.CharField(_("priority"), max_length=10, choices=Priority.choices, default=Priority.ROUTINE)
    target_date = models.DateField(_("target completion"), null=True, blank=True)
    responsibility = models.CharField(_("who pays"), max_length=10, choices=Responsibility.choices,
                                      default=Responsibility.LANDLORD)
    responsibility_reason = models.CharField(_("why"), max_length=200, blank=True)
    status = models.CharField(_("status"), max_length=10, choices=Status.choices, default=Status.REPORTED)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name="maintenance_jobs", verbose_name=_("job owner"))
    contractor = models.ForeignKey(Contractor, on_delete=models.PROTECT, null=True, blank=True, related_name="jobs",
                                   verbose_name=_("contractor"))
    estimate = models.DecimalField(_("estimate (£, net)"), max_digits=12, decimal_places=2, null=True, blank=True,
                                   validators=[MinValueValidator(0)])
    ordered_on = models.DateField(_("order issued"), null=True, blank=True)
    po_number = models.CharField(_("purchase order number"), max_length=40, blank=True)
    completed_on = models.DateField(_("completed"), null=True, blank=True)
    completion_notes = models.TextField(_("work done"), blank=True)
    actual_cost = models.DecimalField(_("final cost (£, net)"), max_digits=12, decimal_places=2, null=True, blank=True,
                                      validators=[MinValueValidator(0)])
    invoice_reference = models.CharField(_("contractor's invoice"), max_length=60, blank=True)
    cancel_reason = models.TextField(_("why it was cancelled"), blank=True)
    contractor_response = models.CharField(_("contractor's answer"), max_length=10, blank=True, choices=[
        ("accepted", _("Accepted")), ("declined", _("Declined"))])
    contractor_response_at = models.DateTimeField(_("answered"), null=True, blank=True)
    attend_on = models.DateField(_("contractor expects to attend"), null=True, blank=True)
    approval_status = models.CharField(_("order approval"), max_length=10, blank=True,
                                       choices=[("pending", _("Waiting")), ("approved", _("Approved")),
                                                ("returned", _("Returned"))])
    approver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="jobs_to_approve", verbose_name=_("approver"))
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="jobs_approved", verbose_name=_("approved by"))
    approved_at = models.DateTimeField(_("approved"), null=True, blank=True)
    approval_requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                              blank=True, related_name="+", verbose_name=_("approval asked for by"))
    approved_amount = models.DecimalField(_("amount approved (£, net)"), max_digits=12, decimal_places=2, null=True,
                                          blank=True)
    approval_comments = models.TextField(_("approver's comments"), blank=True)
    ordered_amount = models.DecimalField(
        _("amount ordered within someone's limit (£, net)"), max_digits=12, decimal_places=2, null=True, blank=True,
        editable=False)
    recharge = models.ForeignKey("ledger.Charge", on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="jobs", editable=False)
    expenditure = models.ForeignKey("servicecharges.Expenditure", on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="jobs", editable=False)

    class Meta:
        ordering = ["-year", "-number"]
        constraints = [models.UniqueConstraint(fields=["year", "number"], name="job_unique_number")]

    def __str__(self):
        return f"{self.reference} {self.title}"

    def get_absolute_url(self):
        return reverse("maintenance:job", args=[self.pk])

    @builtins.property
    def reference(self):
        return f"JOB-{self.year}-{self.number:04d}" if self.number else "JOB-new"

    @builtins.property
    def is_open(self):
        return self.status in self.OPEN

    @builtins.property
    def cost(self):
        return self.actual_cost if self.actual_cost is not None else self.estimate

    def set_target(self):
        days = self.PRIORITY_WORKING_DAYS.get(self.priority)
        if self.priority == self.Priority.EMERGENCY:
            self.target_date = self.reported_on
        elif days:
            self.target_date = add_working_days(self.reported_on, days)

    def rag(self, today=None):
        today = today or date.today()
        if not self.is_open:
            return ("grey", self.get_status_display())
        if self.target_date and self.target_date < today:
            return ("red", _("Past target"))
        if self.priority == self.Priority.EMERGENCY:
            return ("red", _("Emergency"))
        if self.target_date and (self.target_date - today).days <= 2:
            return ("orange", _("Due soon"))
        return ("green", _("On track"))

    def save(self, *args, **kwargs):
        if not self.number:
            with transaction.atomic():
                self.year = self.year or self.reported_on.year
                last = (Job.objects.select_for_update().filter(year=self.year).aggregate(n=Max("number"))["n"]
                        or 0)
                self.number = last + 1
                super().save(*args, **kwargs)
            return
        super().save(*args, **kwargs)


def _job_document_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"maintenance/{instance.job_id}/{uuid.uuid4().hex}.{ext}"


class JobDocument(TimeStampedModel):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="documents")
    description = models.CharField(_("description"), max_length=200)
    file = models.FileField(_("file"), upload_to=_job_document_path, validators=[validate_case_file])
    original_filename = models.CharField(_("original file name"), max_length=255, blank=True)
    from_contractor = models.BooleanField(_("sent by the contractor"), default=False)
    contractor = models.ForeignKey(Contractor, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                   related_name="job_documents", verbose_name=_("contractor who sent it"))

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return self.description



def _repair_photo_path(instance, filename):
    return f"repairs/{instance.report_id}/{filename}"


class RepairReport(TimeStampedModel):
    """A repair reported by a tenant (in the tenant portal) or a council department (its property liaison). It waits
    in the triage queue until estates decide whether it becomes a job."""

    class Source(models.TextChoices):
        TENANT = "tenant", _("Tenant portal")
        DEPARTMENT = "department", _("Council department")

    class Status(models.TextChoices):
        NEW = "new", _("Waiting to be looked at")
        JOB = "job", _("Job raised")
        TENANT = "tenant", _("The tenant's to repair")
        DUPLICATE = "duplicate", _("Already reported")
        CLOSED = "closed", _("Closed without a job")

    property = models.ForeignKey(Property, on_delete=models.PROTECT, related_name="repair_reports",
                                 verbose_name=_("property"))
    lease = models.ForeignKey(Lease, on_delete=models.SET_NULL, null=True, blank=True, related_name="repair_reports",
                              verbose_name=_("agreement"))
    occupier = models.ForeignKey("space.Occupier", on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="repair_reports", verbose_name=_("department"))
    source = models.CharField(_("reported through"), max_length=10, choices=Source.choices)
    portal_account = models.ForeignKey("portal.PortalAccount", on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name="repair_reports", verbose_name=_("tenant portal account"))
    reported_by_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                         related_name="+", verbose_name=_("reported by (PHAEMA user)"))
    reporter_name = models.CharField(_("reported by"), max_length=150)
    contact_phone = models.CharField(_("phone"), max_length=30, blank=True)
    location = models.CharField(_("where"), max_length=200)
    description = models.TextField(_("what is wrong"))
    danger = models.BooleanField(_("someone may be at risk, or the building is unsafe or insecure"), default=False)
    status = models.CharField(_("status"), max_length=10, choices=Status.choices, default=Status.NEW, db_index=True)
    reply = models.TextField(_("reply to the person who reported it"), blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+", verbose_name=_("decided by"))
    decided_at = models.DateTimeField(_("decided"), null=True, blank=True)
    job = models.ForeignKey(Job, on_delete=models.SET_NULL, null=True, blank=True, related_name="repair_reports",
                            verbose_name=_("job"))

    MAX_PHOTOS = 3

    class Meta:
        ordering = ["-danger", "created_at"]
        verbose_name = _("repair report")
        verbose_name_plural = _("repair reports")

    def __str__(self):
        return f"{self.reference} {self.location}"

    @builtins.property
    def reference(self):
        return f"RR-{self.pk:05d}" if self.pk else "RR-new"

    def get_absolute_url(self):
        return reverse("maintenance:report", args=[self.pk])

    def progress(self):
        """What the person who reported it is told: (status, target date or None, who pays or "")."""
        if self.status == self.Status.JOB and self.job_id:
            job = self.job
            label = {Job.Status.REPORTED: _("Job raised"), Job.Status.ORDERED: _("Work ordered"),
                     Job.Status.COMPLETED: _("Work done"), Job.Status.CLOSED: _("Work done"),
                     Job.Status.CANCELLED: _("Job cancelled")}.get(job.status, job.get_status_display())
            return label, job.target_date if job.is_open else None, job.get_responsibility_display()
        if self.status == self.Status.DUPLICATE and self.job_id:
            return self.get_status_display(), self.job.target_date if self.job.is_open else None, \
                self.job.get_responsibility_display()
        if self.status == self.Status.TENANT:
            return self.get_status_display(), None, Responsibility.TENANT.label
        return self.get_status_display(), None, ""


class RepairPhoto(models.Model):
    report = models.ForeignKey(RepairReport, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(_("photo"), upload_to=_repair_photo_path, validators=[validate_image])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]

    def save(self, *args, **kwargs):
        if self.image and not getattr(self.image, "_committed", True):
            self.image = process_image(self.image)
        super().save(*args, **kwargs)



# ------------------------------------------------------------------ contractor portal


class ContractorAccount(TimeStampedModel):
    """A person at a contractor who may sign in at /contractor/ to see and answer the works orders sent to their
    firm. Not a PHAEMA user: no role, and no staff page."""

    contractor = models.ForeignKey(Contractor, on_delete=models.CASCADE, related_name="portal_accounts",
                                   verbose_name=_("contractor"))
    name = models.CharField(_("name"), max_length=200)
    email = models.EmailField(_("email"), unique=True,
                              help_text=_("Sign-in codes are sent here. Each person needs their own address."))
    active = models.BooleanField(_("active"), default=True, help_text=_("Untick to stop this person signing in."))
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", verbose_name=_("invited by"))
    invited_at = models.DateTimeField(_("invitation sent"), null=True, blank=True)
    last_sign_in = models.DateTimeField(_("last signed in"), null=True, blank=True)

    class Meta:
        ordering = ["contractor__name", "name"]
        verbose_name = _("contractor portal account")
        verbose_name_plural = _("contractor portal accounts")

    def __str__(self):
        return f"{self.name} ({self.contractor})"

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)


class ContractorSignInCode(models.Model):
    """A one-time sign-in code for the contractor portal, kept only as a keyed hash."""

    MINUTES = 15
    TRIES = 3

    account = models.ForeignKey(ContractorAccount, on_delete=models.CASCADE, related_name="codes")
    code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    tries = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)

    @staticmethod
    def digest(account_id, code):
        import hashlib
        import hmac

        return hmac.new(settings.SECRET_KEY.encode(), f"contractor-code:{account_id}:{code}".encode(),
                        hashlib.sha256).hexdigest()

    @classmethod
    def issue(cls, account):
        import secrets
        from datetime import timedelta

        from django.utils import timezone

        code = f"{secrets.randbelow(1_000_000):06d}"
        row = cls.objects.create(account=account, code_hash=cls.digest(account.pk, code),
                                 expires_at=timezone.now() + timedelta(minutes=cls.MINUTES))
        return row, code

    @classmethod
    def purge(cls):
        from datetime import timedelta

        from django.utils import timezone

        return cls.objects.filter(created_at__lt=timezone.now() - timedelta(days=1)).delete()[0]

    def matches(self, code):
        import hmac

        from django.utils import timezone

        # Locked, so that guesses sent at the same moment are all counted.
        with transaction.atomic():
            row = type(self).objects.select_for_update().get(pk=self.pk)
            if row.used_at or row.expires_at < timezone.now() or row.tries >= self.TRIES:
                return False
            row.tries += 1
            ok = hmac.compare_digest(row.code_hash, self.digest(row.account_id, code.strip()))
            if ok:
                row.used_at = timezone.now()
            row.save(update_fields=["tries", "used_at"])
        self.tries, self.used_at = row.tries, row.used_at
        return ok


def _update_photo_path(instance, filename):
    return f"maintenance/{instance.job_id}/updates/{uuid.uuid4().hex}.jpg"


class JobUpdate(models.Model):
    """What a contractor said about a job in the portal: accepted, declined, progress (with a photo) or done."""

    class Kind(models.TextChoices):
        ACCEPTED = "accepted", _("Accepted the order")
        DECLINED = "declined", _("Declined the order")
        NOTE = "note", _("Progress")
        COMPLETED = "completed", _("Reported the work done")

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="updates")
    account = models.ForeignKey(ContractorAccount, on_delete=models.SET_NULL, null=True, related_name="updates")
    kind = models.CharField(_("what"), max_length=10, choices=Kind.choices)
    text = models.TextField(_("note"), blank=True)
    photo = models.ImageField(_("photo"), upload_to=_update_photo_path, blank=True, validators=[validate_image])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
        verbose_name = _("contractor update")
        verbose_name_plural = _("contractor updates")

    def __str__(self):
        return f"{self.job.reference}: {self.get_kind_display()}"

    def save(self, *args, **kwargs):
        if self.photo and not getattr(self.photo, "_committed", True):
            self.photo = process_image(self.photo)
        super().save(*args, **kwargs)
# ------------------------------------------------------------------ condition surveys and backlog


def _survey_report_path(instance, filename):
    return f"maintenance/surveys/{instance.property_id}/{uuid.uuid4().hex}.pdf"


class ConditionSurvey(TimeStampedModel):
    """A dated condition survey of a building or site: who carried it out, the overall grade and the work it found.
    The work found is its items, each graded and given a priority and a cost; open items make up the backlog."""

    class Kind(models.TextChoices):
        FULL = "full", _("Full condition survey")
        VISUAL = "visual", _("Visual inspection")
        DESKTOP = "desktop", _("Desktop review")
        SPECIALIST = "specialist", _("Specialist survey (for example roofs or services)")

    class Status(models.TextChoices):
        DRAFT = "draft", _("Being entered")
        FINISHED = "finished", _("Finished")

    property = models.ForeignKey(Property, on_delete=models.PROTECT, related_name="condition_surveys",
                                 verbose_name=_("property"))
    kind = models.CharField(_("kind of survey"), max_length=12, choices=Kind.choices, default=Kind.FULL)
    surveyed_on = models.DateField(_("surveyed on"))
    surveyor = models.CharField(_("surveyor"), max_length=150,
                                help_text=_("The person and firm, or the council's own surveyor."))
    overall_grade = models.CharField(_("overall condition"), max_length=1, choices=Property.Condition.choices,
                                     blank=True)
    next_due = models.DateField(_("next survey due"), null=True, blank=True,
                                help_text=_("Usually five years after this one."))
    notes = models.TextField(_("summary"), blank=True)
    report = models.FileField(_("survey report (PDF)"), upload_to=_survey_report_path, blank=True,
                              validators=[validate_pdf])
    status = models.CharField(_("status"), max_length=10, choices=Status.choices, default=Status.DRAFT)
    finished_on = models.DateField(_("finished on"), null=True, blank=True)

    class Meta:
        ordering = ["-surveyed_on", "-pk"]
        verbose_name = _("condition survey")
        verbose_name_plural = _("condition surveys")

    def __str__(self):
        return f"{self.get_kind_display()}, {self.property.reference}, {self.surveyed_on:%d %b %Y}"

    def get_absolute_url(self):
        return reverse("maintenance:survey", args=[self.pk])

    def save(self, *args, **kwargs):
        if self.next_due is None and self.surveyed_on:
            self.next_due = add_months(self.surveyed_on, 60)
        super().save(*args, **kwargs)

    @builtins.property
    def open_items(self):
        return [i for i in self.items.all() if i.is_open]

    @builtins.property
    def backlog(self):
        return sum((i.estimated_cost or 0 for i in self.open_items if i.priority in SurveyItem.BACKLOG), 0)


class SurveyItem(TimeStampedModel):
    """One piece of work a condition survey found, element by element, with its grade, priority and cost."""

    class Priority(models.IntegerChoices):
        URGENT = 1, _("1 Urgent: health and safety, or to keep the building open (within a year)")
        ESSENTIAL = 2, _("2 Essential: to stop serious deterioration (within two years)")
        DESIRABLE = 3, _("3 Desirable: to stop further deterioration (within five years)")
        LONG_TERM = 4, _("4 Long term: beyond five years")

    class State(models.TextChoices):
        OPEN = "open", _("To do")
        DONE = "done", _("Done")
        NOT_NEEDED = "not_needed", _("No longer needed")

    BACKLOG = (1, 2, 3)  # priorities counted as backlog maintenance: work needed within five years
    YEARS = {1: 0, 2: 1, 3: 3, 4: 5}  # years after the survey the work falls due, if no year is given

    survey = models.ForeignKey(ConditionSurvey, on_delete=models.CASCADE, related_name="items")
    element = models.CharField(_("element"), max_length=12, choices=Category.choices)
    location = models.CharField(_("location"), max_length=150, blank=True)
    description = models.CharField(_("work needed"), max_length=400)
    grade = models.CharField(_("condition"), max_length=1, choices=Component.Condition.choices)
    priority = models.PositiveSmallIntegerField(_("priority"), choices=Priority.choices)
    estimated_cost = models.DecimalField(_("estimated cost (£)"), max_digits=12, decimal_places=0, null=True,
                                         blank=True, validators=[MinValueValidator(0)])
    capital = models.BooleanField(_("capital spending"), default=False)
    due_year = models.PositiveSmallIntegerField(_("year due"), null=True, blank=True,
                                                help_text=_("Left blank, set from the priority."))
    component = models.ForeignKey(Component, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name="survey_items", verbose_name=_("component"))
    job = models.ForeignKey(Job, on_delete=models.SET_NULL, null=True, blank=True, related_name="survey_items",
                            verbose_name=_("job"))
    state = models.CharField(_("state"), max_length=12, choices=State.choices, default=State.OPEN)
    state_note = models.CharField(_("note"), max_length=255, blank=True)

    class Meta:
        ordering = ["priority", "element", "pk"]
        verbose_name = _("condition survey item")
        verbose_name_plural = _("condition survey items")

    def __str__(self):
        return f"{self.get_element_display()}: {self.description[:60]}"

    def save(self, *args, **kwargs):
        if self.due_year is None and self.priority and self.survey_id:
            self.due_year = self.survey.surveyed_on.year + self.YEARS.get(int(self.priority), 0)
        super().save(*args, **kwargs)

    @builtins.property
    def is_open(self):
        if self.state != self.State.OPEN:
            return False
        return not (self.job_id and self.job.status in (Job.Status.COMPLETED, Job.Status.CLOSED))

    @builtins.property
    def status_label(self):
        if self.state != self.State.OPEN:
            return self.get_state_display()
        if self.job_id:
            if self.job.status in (Job.Status.COMPLETED, Job.Status.CLOSED):
                return _("Done (job completed)")
            if self.job.status == Job.Status.CANCELLED:
                return _("To do (job cancelled)")
            return _("Job raised")
        return self.get_state_display()

    def job_priority(self):
        return {1: Job.Priority.URGENT, 2: Job.Priority.ROUTINE}.get(int(self.priority), Job.Priority.PLANNED)
