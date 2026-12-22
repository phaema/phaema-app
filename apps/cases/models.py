# SPDX-License-Identifier: AGPL-3.0-or-later
"""Case management: every piece of estate work, from a lease event or a request, from start to outcome."""
import builtins
import uuid
from datetime import date, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Max
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.core.dates import add_working_days
from apps.core.models import TimeStampedModel
from apps.leases.models import Lease, LeaseEvent, Party
from apps.properties.models import Property


class Stage(models.TextChoices):
    RECEIVED = "received", _("Received")
    INFORMATION = "information", _("Gathering information")
    ASSESSING = "assessing", _("Assessing")
    DECISION = "decision", _("Decision")
    COMPLETING = "completing", _("Completing")


STAGE_ORDER = [s for s, _l in Stage.choices]


def default_visit_parts():
    """What a case type added by a council shows on its site visit sheet until an administrator changes it."""
    return ["facts", "description", "services", "areas", "agreements", "cases"]


class CaseType(models.Model):
    class Group(models.TextChoices):
        CONSENT = "consent", _("Landlord's consents")
        EVENT = "event", _("Lease events")
        MANAGEMENT = "management", _("Lease management")
        INCOME = "income", _("Income recovery")
        VALUATION = "valuation", _("Asset valuation")
        STRATEGY = "strategy", _("Estate strategy")
        ENQUIRY = "enquiry", _("Land and property enquiries")
        OTHER = "other", _("Other activities")

    code = models.SlugField(_("code"), max_length=40, unique=True)
    name = models.CharField(_("name"), max_length=100)
    group = models.CharField(_("group"), max_length=12, choices=Group.choices, default=Group.OTHER)
    description = models.TextField(_("description"), blank=True)
    target_days = models.PositiveSmallIntegerField(
        _("target days to decision"), null=True, blank=True,
        help_text=_("Calendar days from a complete application to the decision. Blank for no target."))
    acknowledge_working_days = models.PositiveSmallIntegerField(
        _("working days to acknowledge"), default=10, help_text=_("Weekends and bank holidays are not counted."))
    statutory_1988 = models.BooleanField(
        _("Landlord and Tenant Act 1988 applies"), default=False,
        help_text=_("Consent to assign, underlet, charge or part with possession: a decision is due within a "
                    "reasonable time, with written reasons for any conditions or refusal."))
    fee = models.DecimalField(_("fixed fee (£, net)"), max_digits=10, decimal_places=2, null=True, blank=True,
                              help_text=_("The council's fixed fee for this kind of case, charged to the tenant."))
    event_type = models.CharField(_("opened from lease events of type"), max_length=10, blank=True,
                                  choices=LeaseEvent.EventType.choices)
    open_days_before = models.PositiveSmallIntegerField(
        _("open automatically (days before the event)"), null=True, blank=True,
        help_text=_("Leave blank to open cases for this event type only by hand."))
    approval_stages = models.JSONField(
        _("approval needed before"), default=list, blank=True,
        help_text=_("Stages a case of this type can only enter once the owner's supervisor has approved, for "
                    "example [\"decision\"]. Choose from: received, information, assessing, decision, completing."))
    heads_of_terms = models.BooleanField(
        _("heads of terms"), default=False,
        help_text=_("Cases record heads of terms covering every item in the RICS Code for leasing business "
                    "premises, and cannot move to the decision until they do."))
    asset_challenge = models.BooleanField(
        _("Asset Challenge"), default=False,
        help_text=_("Cases propose an asset strategy for the property; the decision records it on the property, "
                    "with who decided and the minute reference."))
    visit_parts = models.JSONField(
        _("property information on the site visit sheet"), default=default_visit_parts, blank=True,
        help_text=_("The parts of the property record printed on the site visit sheet for cases of this type. "
                    "The case details and the safety information are always included."))
    tenant_can_start = models.BooleanField(
        _("tenants can ask for this in the tenant portal"), default=False)
    department_can_start = models.BooleanField(
        _("council departments can ask for this"), default=False,
        help_text=_("Property liaisons see it on their building pages, for example space requests."))
    request_guidance = models.TextField(
        _("guidance for people asking"), blank=True,
        help_text=_("Shown on the request form: what to tell the council and what happens next."))
    request_documents = models.TextField(
        _("documents to attach"), blank=True,
        help_text=_("One per line, shown as a list on the request form, for example \"Drawings of the works\"."))
    active = models.BooleanField(_("active"), default=True)
    order = models.PositiveSmallIntegerField(_("order"), default=0)

    class Meta:
        ordering = ["group", "order", "name"]
        verbose_name = _("case type")

    def clean(self):
        bad = [s for s in (self.approval_stages or []) if s not in STAGE_ORDER]
        if bad or not isinstance(self.approval_stages, list):
            raise ValidationError({"approval_stages": _("Use a list of stages, for example [\"decision\"].")})
        from apps.properties.report import ALL_PARTS

        if not isinstance(self.visit_parts, list) or [p for p in self.visit_parts if p not in ALL_PARTS]:
            raise ValidationError({"visit_parts": _("Choose from the parts listed.")})

    def __str__(self):
        return self.name


class CaseTypeTask(models.Model):
    case_type = models.ForeignKey(CaseType, on_delete=models.CASCADE, related_name="task_templates")
    stage = models.CharField(_("stage"), max_length=12, choices=Stage.choices)
    description = models.CharField(_("task"), max_length=200)
    order = models.PositiveSmallIntegerField(_("order"), default=0)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = _("task template")

    def __str__(self):
        return self.description


class CaseTypeChecklistItem(models.Model):
    """One thing to check or record on a site visit for cases of this type. Printed on the site visit sheet."""

    class Kind(models.TextChoices):
        TICK = "tick", _("Tick when checked")
        YES_NO = "yes_no", _("Yes or no")
        TEXT = "text", _("Written answer")
        NUMBER = "number", _("Number or measurement")
        CHOICE = "choice", _("One of a list")

    # Details of the property record an item can check: the recorded value is printed beside the item.
    CHECKS = [
        ("occupation", _("Occupation")), ("use_description", _("Use")), ("building_description", _("Description")),
        ("built", _("Built")), ("construction_type", _("Construction")), ("storeys", _("Storeys")),
        ("roof", _("Roof type and covering")), ("window_type", _("Windows")), ("parking", _("Parking")),
        ("services", _("Services")), ("solar_pv", _("Solar panels")), ("floor_areas", _("Floor areas")),
        ("site_area_ha", _("Site area")), ("site_hazards", _("Site hazards")),
    ]

    case_type = models.ForeignKey(CaseType, on_delete=models.CASCADE, related_name="checklist_items")
    heading = models.CharField(_("heading"), max_length=60, blank=True,
                               help_text=_("Items with the same heading are printed together, for example "
                                           "Outside or Inside."))
    label = models.CharField(_("item"), max_length=200)
    guidance = models.CharField(_("guidance"), max_length=255, blank=True,
                                help_text=_("A short prompt printed under the item."))
    kind = models.CharField(_("answer"), max_length=10, choices=Kind.choices, default=Kind.TICK)
    choices = models.CharField(_("list to choose from"), max_length=200, blank=True,
                               help_text=_("For \"One of a list\": the choices, separated by commas."))
    checks = models.CharField(_("checks the recorded"), max_length=30, blank=True, choices=CHECKS,
                              help_text=_("The value on the property record is printed beside the item, to "
                                          "confirm or correct on site."))
    each_building = models.BooleanField(
        _("for each building"), default=False,
        help_text=_("On a site with several buildings, repeat this item for each one. Leave unticked for things "
                    "checked once for the whole visit."))
    order = models.PositiveSmallIntegerField(_("order"), default=0)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = _("site visit checklist item")

    def __str__(self):
        return self.label

    def clean(self):
        if self.kind == self.Kind.CHOICE and not [c for c in self.choices.split(",") if c.strip()]:
            raise ValidationError({"choices": _("Give the choices, separated by commas.")})


class Case(TimeStampedModel):
    class Status(models.TextChoices):
        OPEN = "open", _("Open")
        ON_HOLD = "on_hold", _("On hold")
        CLOSED = "closed", _("Closed")

    class Decision(models.TextChoices):
        APPROVED = "approved", _("Approved")
        CONDITIONS = "conditions", _("Approved with conditions")
        REFUSED = "refused", _("Refused")
        WITHDRAWN = "withdrawn", _("Withdrawn")
        NONE = "none", _("No decision needed")

    class Received(models.TextChoices):
        EMAIL = "email", _("Email")
        LETTER = "letter", _("Letter")
        PHONE = "phone", _("Phone")
        ONLINE = "online", _("Online form")
        PERSON = "person", _("In person")
        EVENT = "event", _("PHAEMA lease event")
        PORTAL = "portal", _("Tenant portal")
        DEPARTMENT = "dept", _("Council department")
        OTHER = "other", _("Other")

    project = models.ForeignKey("projects.Project", on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="cases", verbose_name=_("project"))
    year = models.PositiveSmallIntegerField(editable=False)
    number = models.PositiveIntegerField(editable=False)
    case_type = models.ForeignKey(CaseType, on_delete=models.PROTECT, related_name="cases", verbose_name=_("type"))
    title = models.CharField(_("title"), max_length=200)
    stage = models.CharField(_("stage"), max_length=12, choices=Stage.choices, default=Stage.RECEIVED)
    status = models.CharField(_("status"), max_length=8, choices=Status.choices, default=Status.OPEN)
    on_hold_reason = models.CharField(_("on hold because"), max_length=200, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name="owned_cases", verbose_name=_("case owner"))
    contributors = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="contributed_cases",
                                          verbose_name=_("contributors"),
                                          help_text=_("For example the legal officer: they can add notes, documents "
                                                      "and correspondence."))
    how_received = models.CharField(_("received by"), max_length=8, choices=Received.choices, default=Received.EMAIL)
    received_on = models.DateField(_("received"), default=date.today,
                                   help_text=_("For consents, the date the written application arrived."))
    acknowledged_on = models.DateField(_("acknowledged"), null=True, blank=True)
    application_complete_on = models.DateField(_("application complete"), null=True, blank=True,
                                               help_text=_("When all the information needed to decide arrived."))
    target_date = models.DateField(_("target decision date"), null=True, blank=True)
    decision = models.CharField(_("decision"), max_length=12, choices=Decision.choices, blank=True)
    decision_on = models.DateField(_("decision sent"), null=True, blank=True)
    reasons = models.TextField(_("reasons and conditions"), blank=True)
    outcome = models.TextField(_("outcome"), blank=True)
    closed_on = models.DateField(_("closed"), null=True, blank=True)
    lease = models.ForeignKey(Lease, on_delete=models.SET_NULL, null=True, blank=True, related_name="cases",
                              verbose_name=_("agreement"))
    property = models.ForeignKey(Property, on_delete=models.SET_NULL, null=True, blank=True, related_name="cases",
                                 verbose_name=_("property"))
    party = models.ForeignKey(Party, on_delete=models.SET_NULL, null=True, blank=True, related_name="cases",
                              verbose_name=_("applicant"))
    event = models.ForeignKey(LeaseEvent, on_delete=models.SET_NULL, null=True, blank=True, related_name="cases",
                              verbose_name=_("lease event"))
    applicant_reference = models.CharField(_("applicant's reference"), max_length=60, blank=True)
    portal_account = models.ForeignKey("portal.PortalAccount", on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name="cases", verbose_name=_("asked by (tenant portal)"))
    occupier = models.ForeignKey("space.Occupier", on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="cases", verbose_name=_("department asking"))
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="+", verbose_name=_("asked by"))
    iken_matter = models.CharField(_("Iken matter number"), max_length=60, blank=True)
    crm_reference = models.CharField(_("CRM reference"), max_length=60, blank=True)
    # New lettings and renewals
    heads_of_terms = models.JSONField(_("heads of terms"), default=dict, blank=True)
    tenant_represented = models.CharField(_("tenant has a professional adviser"), max_length=3, blank=True,
                                          choices=[("yes", _("Yes")), ("no", _("No"))])
    code_given_on = models.DateField(_("RICS Code given to the tenant"), null=True, blank=True)
    notice_kind = models.CharField(_("1954 Act notice"), max_length=3, blank=True,
                                   choices=[("s25", _("Section 25 notice from the council")),
                                            ("s26", _("Section 26 request from the tenant"))])
    notice_served_on = models.DateField(_("notice given"), null=True, blank=True)
    notice_date = models.DateField(_("date in the notice"), null=True, blank=True,
                                   help_text=_("The termination date in a section 25 notice, or the start date of "
                                               "the new tenancy in a section 26 request."))
    landlord_opposes = models.BooleanField(_("council opposes a new tenancy"), default=False)
    opposition_grounds = models.CharField(_("grounds of opposition"), max_length=100, blank=True,
                                          help_text=_("Section 30(1) paragraphs, for example (f) redevelopment."))
    # Asset Challenge
    proposed_strategy = models.ForeignKey(
        "properties.AssetStrategyOption", on_delete=models.PROTECT, null=True, blank=True, related_name="+",
        verbose_name=_("proposed asset strategy"))
    decided_by = models.CharField(
        _("decided by"), max_length=120, blank=True,
        help_text=_("For example Head of Estates, Cabinet or the Asset Management Board."))
    meeting_on = models.DateField(_("meeting date"), null=True, blank=True)
    minute_reference = models.CharField(_("minute or decision reference"), max_length=60, blank=True)
    # Dilapidations
    dilaps_schedule_value = models.DecimalField(_("schedule of dilapidations (£)"), max_digits=12,
                                                decimal_places=2, null=True, blank=True)
    dilaps_served_on = models.DateField(_("schedule served"), null=True, blank=True)
    dilaps_response_value = models.DecimalField(_("tenant's response (£)"), max_digits=12, decimal_places=2,
                                                null=True, blank=True)
    dilaps_response_on = models.DateField(_("response received"), null=True, blank=True)
    dilaps_settlement_value = models.DecimalField(_("settlement (£)"), max_digits=12, decimal_places=2, null=True,
                                                  blank=True)
    dilaps_settled_on = models.DateField(_("settled"), null=True, blank=True)
    dilaps_costs = models.DecimalField(_("council's costs (£)"), max_digits=12, decimal_places=2, null=True,
                                       blank=True)
    dilaps_notes = models.TextField(_("dilapidations notes"), blank=True)
    # Conflicts of interest
    conflict = models.CharField(_("conflicts of interest"), max_length=8, blank=True,
                                choices=[("none", _("None")), ("declared", _("Declared"))])
    conflict_details = models.TextField(_("conflict declared and how it is managed"), blank=True)
    conflict_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="+", verbose_name=_("declared by"))
    conflict_on = models.DateField(_("declared"), null=True, blank=True)
    fee_charge = models.ForeignKey("ledger.Charge", on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="cases", editable=False)

    class Meta:
        ordering = ["-year", "-number"]
        constraints = [models.UniqueConstraint(fields=["year", "number"], name="case_unique_number")]

    def __str__(self):
        return f"{self.display_reference} {self.title}"

    def get_absolute_url(self):
        return reverse("cases:detail", args=[self.pk])

    @builtins.property
    def reference(self):
        return f"CAS-{self.year}-{self.number:04d}" if self.number else "CAS-new"

    @builtins.property
    def main_property(self):
        if self.property_id:
            return self.property
        if self.lease_id:
            return self.lease.properties.first()
        return None

    @builtins.property
    def display_reference(self):
        prop = self.main_property
        return f"{self.reference}/{prop.reference}" if prop else self.reference

    @builtins.property
    def acknowledge_due(self):
        return add_working_days(self.received_on, self.case_type.acknowledge_working_days)

    @builtins.property
    def is_open(self):
        return self.status != self.Status.CLOSED

    def days_left(self, today=None):
        if not self.target_date or self.decision_on or not self.is_open:
            return None
        return (self.target_date - (today or date.today())).days

    def rag(self, today=None):
        if not self.is_open:
            return ("grey", self.get_status_display())
        if self.status == self.Status.ON_HOLD:
            return ("grey", _("On hold"))
        left = self.days_left(today)
        if left is None:
            return ("blue", self.get_stage_display())
        if left < 0:
            return ("red", _("Past target"))
        if left <= 7:
            return ("orange", _("Due within a week"))
        return ("green", _("On track"))

    def refresh_target(self):
        days = self.case_type.target_days
        if days:
            self.target_date = (self.application_complete_on or self.received_on) + timedelta(days=days)
        elif self.event_id and not self.target_date:
            self.target_date = self.event.due_date

    def clean(self):
        if self.decision in (self.Decision.CONDITIONS, self.Decision.REFUSED) and not self.reasons.strip() \
                and self.case_type_id and self.case_type.statutory_1988:
            raise ValidationError({"reasons": _("Give written reasons for conditions or a refusal.")})

    def save(self, *args, **kwargs):
        if not self.number:
            self.year = self.year or (self.received_on or date.today()).year
            with transaction.atomic():
                last = Case.objects.select_for_update().filter(year=self.year).aggregate(n=Max("number"))["n"]
                self.number = (last or 0) + 1
                super().save(*args, **kwargs)
            return
        super().save(*args, **kwargs)


class CaseTask(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="tasks")
    stage = models.CharField(_("stage"), max_length=12, choices=Stage.choices)
    description = models.CharField(_("task"), max_length=200)
    due_date = models.DateField(_("due"), null=True, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name="case_tasks")
    done_on = models.DateField(_("done"), null=True, blank=True)
    done_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="+")
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "pk"]

    def __str__(self):
        return self.description


class AgentInstruction(TimeStampedModel):
    """An agent instructed to market a vacant property, on a marketing case: the terms of the instruction, the fee and
    the asking terms, from instruction to the end of it."""

    class Basis(models.TextChoices):
        SOLE = "sole", _("Sole agency")
        JOINT = "joint", _("Joint sole agency")
        MULTI = "multi", _("Multiple agency")
        SOLE_RIGHTS = "sole_rights", _("Sole letting (or selling) rights")
        IN_HOUSE = "in_house", _("Marketed by the council itself")

    class Status(models.TextChoices):
        ACTIVE = "active", _("Instructed")
        LET = "let", _("Let or sold")
        WITHDRAWN = "withdrawn", _("Withdrawn")
        EXPIRED = "expired", _("Ended")

    case = models.ForeignKey("Case", on_delete=models.CASCADE, related_name="instructions")
    agent = models.ForeignKey(Party, verbose_name=_("agent"), null=True, blank=True, on_delete=models.PROTECT,
                              related_name="instructions", help_text=_("Blank when the council markets it itself."))
    basis = models.CharField(_("basis"), max_length=12, choices=Basis.choices, default=Basis.SOLE)
    instructed_on = models.DateField(_("instructed"))
    expires_on = models.DateField(_("instruction ends"), null=True, blank=True,
                                  help_text=_("The end of any sole agency period."))
    fee_pct = models.DecimalField(_("fee (% of first year's rent or price)"), max_digits=5, decimal_places=2,
                                  null=True, blank=True)
    fee_fixed = models.DecimalField(_("fixed fee (£)"), max_digits=10, decimal_places=2, null=True, blank=True)
    fee_notes = models.CharField(_("fee terms"), max_length=255, blank=True,
                                 help_text=_("For example: plus VAT, payable on completion, marketing costs capped."))
    asking_rent = models.DecimalField(_("asking rent a year (£)"), max_digits=12, decimal_places=2, null=True,
                                      blank=True)
    asking_price = models.DecimalField(_("asking price (£)"), max_digits=14, decimal_places=2, null=True, blank=True)
    terms = models.CharField(_("terms offered"), max_length=255, blank=True,
                             help_text=_("For example: new full repairing lease, 5 years or more."))
    board = models.BooleanField(_("board up"), default=False)
    status = models.CharField(_("status"), max_length=10, choices=Status.choices, default=Status.ACTIVE)
    ended_on = models.DateField(_("ended"), null=True, blank=True)
    notes = models.TextField(_("notes"), blank=True)

    class Meta:
        ordering = ["case", "-instructed_on", "-pk"]
        verbose_name = _("agent instruction")

    def __str__(self):
        who = self.agent.name if self.agent_id else _("in-house")
        return f"{who}: {self.get_basis_display()} from {self.instructed_on:%d %b %Y}"

    def get_absolute_url(self):
        return self.case.get_absolute_url() + "#marketing"

    def clean(self):
        super().clean()
        if self.basis != self.Basis.IN_HOUSE and not self.agent_id:
            raise ValidationError({"agent": _("Choose the agent, or choose marketed by the council itself.")})

    @property
    def fee_text(self):
        parts = []
        if self.fee_pct is not None:
            parts.append(f"{self.fee_pct.normalize():f}%")
        if self.fee_fixed is not None:
            parts.append(f"£{self.fee_fixed:,.2f}")
        text = " or ".join(parts)
        return f"{text} ({self.fee_notes})" if text and self.fee_notes else text or self.fee_notes

    def expiring(self, today=None):
        today = today or date.today()
        return self.status == self.Status.ACTIVE and self.expires_on and self.expires_on <= today + timedelta(days=14)


class CaseNote(TimeStampedModel):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="notes")
    text = models.TextField(_("note"))
    confidential = models.BooleanField(_("confidential"), default=False,
                                       help_text=_("Only the case owner and administrators can see it."))

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.text[:60]


def _case_file_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"cases/{instance.case_id}/{uuid.uuid4().hex}.{ext}"


ALLOWED = {"pdf", "jpg", "jpeg", "png", "eml", "msg", "docx", "xlsx", "doc", "xls", "txt", "csv"}
MAX_BYTES = 25 * 1024 * 1024


def validate_case_file(file):
    name = getattr(file, "name", "") or ""
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in ALLOWED:
        raise ValidationError(_("Upload a PDF, image, email (.eml or .msg), Word, Excel, text or CSV file."))
    if file.size > MAX_BYTES:
        raise ValidationError(_("The file must be smaller than 25 MB."))
    file.seek(0)
    head = file.read(8)
    file.seek(0)
    signatures = {"pdf": [b"%PDF-"], "png": [b"\x89PNG"], "jpg": [b"\xff\xd8"], "jpeg": [b"\xff\xd8"],
                  "docx": [b"PK"], "xlsx": [b"PK"], "doc": [b"\xd0\xcf\x11\xe0"], "xls": [b"\xd0\xcf\x11\xe0"],
                  "msg": [b"\xd0\xcf\x11\xe0"]}
    if ext in signatures and not any(head.startswith(s) for s in signatures[ext]):
        raise ValidationError(_("The file's contents do not match its type."))


class Correspondence(TimeStampedModel):
    class Direction(models.TextChoices):
        IN = "in", _("Received")
        OUT = "out", _("Sent")

    class Method(models.TextChoices):
        EMAIL = "email", _("Email")
        LETTER = "letter", _("Letter")
        PHONE = "phone", _("Phone call")
        MEETING = "meeting", _("Meeting")
        ONLINE = "online", _("Online request")
        OTHER = "other", _("Other")

    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="correspondence")
    direction = models.CharField(_("direction"), max_length=3, choices=Direction.choices, default=Direction.IN)
    method = models.CharField(_("method"), max_length=8, choices=Method.choices, default=Method.EMAIL)
    on = models.DateField(_("date"), default=date.today)
    correspondent = models.CharField(_("from or to"), max_length=250, blank=True)
    subject = models.CharField(_("subject"), max_length=250, blank=True)
    summary = models.TextField(_("summary or text"), blank=True)
    file = models.FileField(_("saved email or letter"), upload_to=_case_file_path, blank=True,
                            validators=[validate_case_file])
    original_filename = models.CharField(max_length=255, blank=True, editable=False)

    class Meta:
        ordering = ["-on", "-pk"]
        verbose_name_plural = _("correspondence")

    def __str__(self):
        return self.subject or self.get_method_display()


class CaseDocument(TimeStampedModel):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="documents")
    description = models.CharField(_("description"), max_length=200)
    file = models.FileField(_("file"), upload_to=_case_file_path, validators=[validate_case_file])
    original_filename = models.CharField(max_length=255, blank=True, editable=False)
    correspondence = models.ForeignKey(Correspondence, on_delete=models.CASCADE, null=True, blank=True,
                                       related_name="attachments")
    shared_with_requester = models.BooleanField(
        _("shared with the person who asked"), default=False,
        help_text=_("For requests from the tenant portal or a council department: they can see and download it."))

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.description


class Approval(TimeStampedModel):
    """A request for the supervisor's approval before a case enters a stage."""

    class Status(models.TextChoices):
        PENDING = "pending", _("Waiting for approval")
        APPROVED = "approved", _("Approved")
        RETURNED = "returned", _("Returned with comments")
        WITHDRAWN = "withdrawn", _("Withdrawn")

    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="approvals")
    stage = models.CharField(_("to move to"), max_length=12, choices=Stage.choices)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                     related_name="approvals_requested")
    approver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                 related_name="approvals_to_give")
    recommendation = models.TextField(_("recommendation"))
    decision = models.CharField(_("decision recommended"), max_length=12, choices=Case.Decision.choices, blank=True)
    status = models.CharField(_("status"), max_length=10, choices=Status.choices, default=Status.PENDING)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+")
    decided_at = models.DateTimeField(_("decided"), null=True, blank=True)
    comments = models.TextField(_("approver's comments"), blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Approval for {self.case.reference}: {self.get_stage_display()}"


# ------------------------------------------------------------------ site visits (the visit sheet, level B)

def _visit_photo_path(instance, filename):
    return f"cases/{instance.visit.case_id}/visits/{uuid.uuid4().hex}.jpg"


class SiteVisit(TimeStampedModel):
    """A visit made for a case, filled in on the phone from the case type's checklist and kept as a dated record."""

    class Status(models.TextChoices):
        DRAFT = "draft", _("In progress")
        FINISHED = "finished", _("Finished")

    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="visits")
    property = models.ForeignKey(Property, on_delete=models.PROTECT, related_name="site_visits",
                                 verbose_name=_("property"))
    visited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                   related_name="site_visits", verbose_name=_("visited by"))
    visited_on = models.DateField(_("date of visit"), default=date.today)
    time = models.CharField(_("time"), max_length=40, blank=True, help_text=_("For example 10:30 to 12:00."))
    weather = models.CharField(_("weather"), max_length=120, blank=True)
    people_met = models.CharField(_("people met"), max_length=255, blank=True)
    notes = models.TextField(_("general notes"), blank=True)
    follow_up = models.TextField(_("to follow up"), blank=True)
    status = models.CharField(_("status"), max_length=10, choices=Status.choices, default=Status.DRAFT)
    finished_on = models.DateField(_("finished on"), null=True, blank=True)

    class Meta:
        ordering = ["-visited_on", "-pk"]
        verbose_name = _("site visit")
        verbose_name_plural = _("site visits")

    def __str__(self):
        return f"Site visit {self.visited_on:%d %b %Y}: {self.case.display_reference}"

    def get_absolute_url(self):
        return reverse("cases:visit", args=[self.case_id, self.pk])

    @builtins.property
    def is_finished(self):
        return self.status == self.Status.FINISHED


class SiteVisitAnswer(models.Model):
    """One checklist item on one visit, for the whole visit or for one building. The item's wording and the value
    recorded at the start are copied in, so later changes to the checklist or the record do not rewrite the visit."""

    visit = models.ForeignKey(SiteVisit, on_delete=models.CASCADE, related_name="answers")
    item = models.ForeignKey(CaseTypeChecklistItem, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="answers")
    building = models.ForeignKey(Property, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                                 help_text=_("For items answered for each building on a site."))
    heading = models.CharField(_("heading"), max_length=60, blank=True)
    label = models.CharField(_("item"), max_length=200)
    guidance = models.CharField(_("guidance"), max_length=255, blank=True)
    kind = models.CharField(_("answer"), max_length=10, choices=CaseTypeChecklistItem.Kind.choices)
    choices = models.CharField(_("list to choose from"), max_length=200, blank=True)
    checks = models.CharField(_("checks the recorded"), max_length=30, blank=True)
    recorded = models.CharField(_("recorded at the start"), max_length=400, blank=True)
    order = models.PositiveIntegerField(default=0)
    value = models.TextField(_("found on site"), blank=True)
    note = models.CharField(_("note"), max_length=500, blank=True)
    answered_at = models.DateTimeField(null=True, blank=True)

    class Resolution(models.TextChoices):
        APPLIED = "applied", _("Record updated")
        KEPT = "kept", _("Record left as it was")

    resolution = models.CharField(_("difference from the record"), max_length=8, choices=Resolution.choices,
                                  blank=True)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="+")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = _("site visit answer")

    def __str__(self):
        return self.label

    def choice_list(self):
        return [c.strip() for c in self.choices.split(",") if c.strip()]

    @builtins.property
    def target(self):
        """The property this answer is about: its building, or the visit's property."""
        return self.building if self.building_id else self.visit.property

    def shown(self):
        """The answer as text: "Checked", "Yes", the choice, or what was written."""
        if self.kind == CaseTypeChecklistItem.Kind.TICK:
            return "Checked" if self.value else ""
        if self.kind == CaseTypeChecklistItem.Kind.YES_NO:
            return {"yes": "Yes", "no": "No"}.get(self.value, "")
        return self.value


class SiteVisitPhoto(TimeStampedModel):
    """A photo taken on a visit. Resized and stripped of location data like every photo in PHAEMA. It stays with the
    visit; the surveyor can also add it to the property's photos."""

    visit = models.ForeignKey(SiteVisit, on_delete=models.CASCADE, related_name="photos")
    answer = models.ForeignKey(SiteVisitAnswer, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name="photos", verbose_name=_("about"))
    image = models.ImageField(_("photo"), upload_to=_visit_photo_path)
    caption = models.CharField(_("caption"), max_length=200, blank=True)
    property_photo = models.ForeignKey("properties.PropertyPhoto", on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name="+", verbose_name=_("also on the property"))

    class Meta:
        ordering = ["pk"]
        verbose_name = _("site visit photo")

    def __str__(self):
        return self.caption or f"Photo {self.pk}"

    def save(self, *args, **kwargs):
        from apps.core.files import process_image

        if self.image and not getattr(self.image, "_committed", True):
            self.image = process_image(self.image)
        super().save(*args, **kwargs)
