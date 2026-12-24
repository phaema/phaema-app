# SPDX-License-Identifier: AGPL-3.0-or-later
"""Leases, licences and other occupational agreements, and the parties to them."""
import secrets
import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

from apps.core.files import validate_pdf
from apps.core.models import TimeStampedModel
from apps.properties.models import Property


class Party(TimeStampedModel):
    """A tenant, licensee, landlord, guarantor or other party to an agreement."""

    class PartyType(models.TextChoices):
        COMPANY = "company", _("Company")
        LLP = "llp", _("Limited liability partnership")
        CHARITY = "charity", _("Charity or community group")
        PUBLIC = "public", _("Public body")
        SOLE_TRADER = "sole_trader", _("Sole trader or individual")
        PARTNERSHIP = "partnership", _("Partnership")
        OTHER = "other", _("Other")

    name = models.CharField(_("name"), max_length=200)
    party_type = models.CharField(_("type"), max_length=20, choices=PartyType.choices)
    company_number = models.CharField(_("company number"), max_length=10, blank=True)
    charity_number = models.CharField(_("charity number"), max_length=12, blank=True)
    contact_name = models.CharField(_("contact name"), max_length=200, blank=True)
    email = models.EmailField(_("email"), blank=True)
    phone = models.CharField(_("phone"), max_length=30, blank=True)
    address = models.TextField(_("correspondence address"), blank=True)
    finance_customer_ref = models.CharField(
        _("finance system customer number"), max_length=30, blank=True,
        help_text=_("The debtor or customer reference in the council's finance system."),
    )
    notes = models.TextField(_("notes"), blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("party")
        verbose_name_plural = _("parties")

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("leases:party", args=[self.pk])

    def arrangements(self):
        """Every agreement this party is involved in, with its role, newest first within status."""
        rows = []
        qs = Lease.objects.filter(models.Q(counterparty=self) | models.Q(guarantor=self)).distinct()
        for lease in qs.select_related("counterparty").prefetch_related("properties").order_by("status", "-term_start"):
            if lease.guarantor_id == self.pk and lease.counterparty_id != self.pk:
                role = _("Guarantor")
            elif lease.direction == Lease.Direction.IN:
                role = _("Landlord")
            else:
                role = _("Tenant") if lease.agreement_type != Lease.AgreementType.LICENCE else _("Licensee")
            rows.append({"lease": lease, "role": role, "properties": list(lease.properties.all())})
        seen = {row["lease"].pk for row in rows}
        for dealing in (Dealing.objects.filter(from_party=self, kind=Dealing.Kind.ASSIGNMENT,
                                               status=Dealing.Status.COMPLETED)
                        .select_related("lease", "lease__counterparty").prefetch_related("lease__properties")):
            if dealing.lease_id in seen:
                continue
            seen.add(dealing.lease_id)
            role = _("Former tenant (guarantor under an AGA)") if dealing.aga else _("Former tenant")
            rows.append({"lease": dealing.lease, "role": role, "properties": list(dealing.lease.properties.all())})
        return rows

    def properties_involved(self):
        """Distinct properties across all of this party's agreements."""
        seen = {}
        for row in self.arrangements():
            for p in row["properties"]:
                seen.setdefault(p.pk, p)
        return sorted(seen.values(), key=lambda p: p.reference)


class IndexSeries(TimeStampedModel):
    """A published price index used for index-linked rent reviews, such as CPI, CPIH or RPI."""

    code = models.CharField(_("code"), max_length=20, unique=True, help_text=_("Short name, e.g. CPI."))
    name = models.CharField(_("name"), max_length=200)
    ons_series = models.CharField(
        _("ONS series ID"), max_length=10, blank=True,
        help_text=_("The Office for National Statistics series, e.g. D7BT for CPI, L522 for CPIH or CHAW for RPI. "
                    "With this set, PHAEMA fetches new monthly figures itself."))
    ons_dataset = models.CharField(_("ONS dataset"), max_length=10, blank=True, default="mm23")
    notes = models.TextField(_("notes"), blank=True)

    class Meta:
        ordering = ["code"]
        verbose_name = _("price index")
        verbose_name_plural = _("price indices")

    def __str__(self):
        return self.code

    def value_for(self, month):
        """The published figure for a month (any date in it), or None if not held."""
        figure = self.figures.filter(month=month.replace(day=1)).first()
        return figure.value if figure else None

    @property
    def latest(self):
        return self.figures.order_by("-month").first()


class IndexFigure(models.Model):
    """One month's figure for a price index."""

    series = models.ForeignKey(IndexSeries, on_delete=models.CASCADE, related_name="figures")
    month = models.DateField(_("month"), help_text=_("The first day of the month the figure is for."))
    value = models.DecimalField(_("index value"), max_digits=10, decimal_places=3)

    class Meta:
        ordering = ["series", "-month"]
        constraints = [models.UniqueConstraint(fields=["series", "month"], name="one_index_figure_a_month")]
        verbose_name = _("index figure")
        verbose_name_plural = _("index figures")

    def __str__(self):
        return f"{self.series.code} {self.month:%b %Y}: {self.value}"


class Lease(TimeStampedModel):
    """A lease, licence or other agreement under which land or property is occupied."""

    class Direction(models.TextChoices):
        OUT = "out", _("Let out by the council (council is landlord)")
        IN = "in", _("Held by the council (council is tenant)")

    class AgreementType(models.TextChoices):
        LEASE = "lease", _("Lease")
        LICENCE = "licence", _("Licence")
        TENANCY_AT_WILL = "taw", _("Tenancy at will")
        AGREEMENT_FOR_LEASE = "afl", _("Agreement for lease")
        FBT = "fbt", _("Farm business tenancy")
        WAYLEAVE = "wayleave", _("Wayleave")
        EASEMENT = "easement", _("Easement")
        CONCESSION = "concession", _("Concession")
        OTHER = "other", _("Other")

    class Status(models.TextChoices):
        PROPOSED = "proposed", _("Proposed (heads of terms)")
        CURRENT = "current", _("Current")
        HOLDING_OVER = "holding_over", _("Holding over")
        ENDED = "ended", _("Ended")

    class Security(models.TextChoices):
        INSIDE = "inside", _("Inside the 1954 Act (security of tenure)")
        CONTRACTED_OUT = "contracted_out", _("Contracted out of the 1954 Act")
        NOT_APPLICABLE = "na", _("Not applicable")
        UNKNOWN = "unknown", _("Not known")

    class RentFrequency(models.TextChoices):
        QUARTER_DAYS = "quarter_days", _("Quarterly in advance (usual quarter days)")
        QUARTERLY = "quarterly", _("Quarterly in advance (other dates)")
        MONTHLY = "monthly", _("Monthly in advance")
        ANNUALLY = "annually", _("Annually in advance")
        PEPPERCORN = "peppercorn", _("Peppercorn / no rent")

    class ReviewBasis(models.TextChoices):
        OPEN_MARKET_UPWARDS = "om_up", _("Open market, upwards only")
        OPEN_MARKET = "om", _("Open market, upwards or downwards")
        RPI = "rpi", _("RPI linked")
        CPI = "cpi", _("CPI linked")
        CPIH = "cpih", _("CPIH linked")
        FIXED = "fixed", _("Fixed increases")
        TURNOVER = "turnover", _("Turnover")
        NONE = "none", _("No reviews")

    class Repairing(models.TextChoices):
        FRI = "fri", _("Full repairing and insuring")
        IRI = "iri", _("Internal repairing and insuring")
        LIMITED = "limited", _("Limited by schedule of condition")
        LANDLORD = "landlord", _("Landlord repairs")
        OTHER = "other", _("Other (see notes)")

    class Insurance(models.TextChoices):
        LANDLORD_RECHARGED = "landlord_recharged", _("Landlord insures and recharges")
        LANDLORD = "landlord", _("Landlord insures, not recharged")
        TENANT = "tenant", _("Tenant insures")

    class AlienationTerms(models.TextChoices):
        CONSENT = "consent", _("Allowed with consent (not to be unreasonably withheld)")
        ABSOLUTE = "absolute", _("Not allowed (absolute bar)")
        FREE = "free", _("Allowed without consent")

    class InterestBasis(models.TextChoices):
        BASE_PLUS = "base_plus", _("Bank of England base rate plus a margin")
        FIXED = "fixed", _("A fixed yearly rate")

    class Ifrs16Treatment(models.TextChoices):
        ON_BALANCE_SHEET = "", _("Right-of-use asset and lease liability")
        SHORT_TERM = "short_term", _("Short-term lease (12 months or less): exempt")
        LOW_VALUE = "low_value", _("Low-value asset: exempt")
        NOT_A_LEASE = "not_lease", _("Not a lease under IFRS 16")

    class ArrearsReferral(models.TextChoices):
        DEBT_COLLECTORS = "debt", _("External debt collectors")
        LEGAL = "legal", _("Legal")

    reference = models.CharField(_("reference"), max_length=30, unique=True)
    direction = models.CharField(_("direction"), max_length=3, choices=Direction.choices, default=Direction.OUT)
    agreement_type = models.CharField(_("agreement type"), max_length=20, choices=AgreementType.choices)
    status = models.CharField(_("status"), max_length=20, choices=Status.choices, default=Status.CURRENT)
    properties = models.ManyToManyField(Property, related_name="leases", verbose_name=_("premises"))
    premises_description = models.CharField(
        _("premises description"), max_length=255, blank=True,
        help_text=_("As described in the lease, e.g. 'Ground floor shop and rear yard'."),
    )
    counterparty = models.ForeignKey(
        Party, verbose_name=_("tenant or landlord"), on_delete=models.PROTECT, related_name="leases",
        help_text=_("The tenant or licensee for agreements let out; the landlord for agreements held."),
    )
    guarantor = models.ForeignKey(
        Party, verbose_name=_("guarantor"), null=True, blank=True, on_delete=models.PROTECT, related_name="guarantees"
    )

    # Dates
    lease_date = models.DateField(_("date of agreement"), null=True, blank=True)
    term_start = models.DateField(_("term start"))
    term_end = models.DateField(_("contractual expiry"), null=True, blank=True,
                                help_text=_("Leave blank for periodic or rolling agreements."))
    actual_end = models.DateField(_("date ended"), null=True, blank=True,
                                  help_text=_("When the agreement actually ended (surrender, forfeiture, expiry)."))
    security_of_tenure = models.CharField(_("security of tenure"), max_length=20, choices=Security.choices,
                                          default=Security.UNKNOWN)

    # Rent
    annual_rent = models.DecimalField(_("current annual rent (£)"), max_digits=12, decimal_places=2,
                                      default=0, validators=[MinValueValidator(0)])
    rent_frequency = models.CharField(_("rent payable"), max_length=20, choices=RentFrequency.choices,
                                      default=RentFrequency.QUARTER_DAYS)
    vat_chargeable = models.BooleanField(_("VAT charged on rent"), default=False,
                                         help_text=_("Tick if the council has opted to tax and charges VAT."))
    deposit = models.DecimalField(_("rent deposit (£)"), max_digits=12, decimal_places=2, null=True, blank=True)
    deposit_held = models.CharField(_("deposit held"), max_length=200, blank=True,
                                    help_text=_("Where the deposit is held, for example the deposit account and the "
                                                "deed's date."))
    deposit_interest = models.CharField(_("interest on the deposit"), max_length=200, blank=True,
                                        help_text=_("Who it belongs to and when it is paid, for example \"to the "
                                                    "tenant, yearly, at base rate\"."))
    deposit_deed_date = models.DateField(_("deposit deed dated"), null=True, blank=True)
    rates_excluded = models.BooleanField(_("rent excludes business rates"), default=True,
                                         help_text=_("Untick if the rent includes business rates."))
    rent_free_until = models.DateField(
        _("rent-free until"), null=True, blank=True,
        help_text=_("The last day of any rent-free period. Rent starts the next day; PHAEMA adds an event for it."))
    incentives = models.TextField(_("rent-free period or other incentive"), blank=True,
                                  help_text=_("Details, for example \"6 months rent-free, then half rent for 6 "
                                              "months\", or a fitting-out contribution."))

    # Reviews
    review_basis = models.CharField(_("rent review basis"), max_length=20, choices=ReviewBasis.choices,
                                    default=ReviewBasis.NONE)
    review_interval_years = models.PositiveSmallIntegerField(_("review every (years)"), null=True, blank=True)
    next_review_date = models.DateField(_("next rent review"), null=True, blank=True)
    time_of_essence = models.BooleanField(
        _("time is of the essence"), default=False,
        help_text=_("Tick if the lease makes time of the essence for the rent review, so that a missed date in "
                    "the review timetable can lose the review. These reviews are highlighted on the dashboard."))

    # Index-linked reviews
    index_series = models.ForeignKey(
        IndexSeries, verbose_name=_("index"), null=True, blank=True, on_delete=models.PROTECT, related_name="leases",
        help_text=_("For index-linked reviews: the index the rent follows."))
    index_base_month = models.DateField(
        _("base index month"), null=True, blank=True,
        help_text=_("The month of the index figure the current rent is based on (any day in the month). PHAEMA "
                    "moves it on at each index-linked review."))
    index_lag_months = models.PositiveSmallIntegerField(
        _("index months before the review"), default=0,
        help_text=_("Use the figure for the month this many months before the review date, as the lease says "
                    "(often 2 or 3, because figures are published a month later). 0 means the review month."))
    index_cap_pct = models.DecimalField(
        _("cap (% a year)"), max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)], help_text=_("The most the rent may rise each year. Blank for no cap."))
    index_collar_pct = models.DecimalField(
        _("collar (% a year)"), max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
        help_text=_("The least the rent must rise each year. Blank for no collar."))
    index_compounded = models.BooleanField(
        _("cap and collar compound"), default=True,
        help_text=_("Ticked: the yearly cap and collar compound over the years since the last review (the usual "
                    "drafting). Unticked: they are simply multiplied by the number of years."))
    index_upward_only = models.BooleanField(_("upwards only"), default=True,
                                            help_text=_("The rent never falls at an index-linked review."))

    # IFRS 16, for agreements the council holds (finance's lease accounting)
    ifrs16_treatment = models.CharField(
        _("IFRS 16 treatment"), max_length=12, choices=Ifrs16Treatment.choices, blank=True,
        help_text=_("As finance has decided. Most leases the council holds go on the balance sheet."))
    ifrs16_lease_end = models.DateField(
        _("IFRS 16 lease term ends"), null=True, blank=True,
        help_text=_("Leave blank to use the contractual expiry. Earlier if the council is reasonably certain to "
                    "break; later if it is reasonably certain to renew or extend; for a periodic tenancy, the end "
                    "finance expects."))
    ifrs16_notes = models.CharField(_("IFRS 16 notes"), max_length=255, blank=True,
                                    help_text=_("For example why an option is or is not reasonably certain."))

    # Rent account
    demands_on_hold = models.BooleanField(
        _("rent demands on hold"), default=False,
        help_text=_("While ticked, demand runs raise no rent or service charge on this agreement."))
    demands_on_hold_reason = models.CharField(_("on hold because"), max_length=200, blank=True)
    billing_contact_name = models.CharField(
        _("billing contact name"), max_length=200, blank=True,
        help_text=_("Leave the billing contact blank to use the tenant's main contact."))
    billing_email = models.EmailField(_("billing email"), blank=True)
    billing_phone = models.CharField(_("billing phone"), max_length=30, blank=True)
    billing_address = models.TextField(_("billing address"), blank=True)
    interest_basis = models.CharField(
        _("interest on late rent"), max_length=10, choices=InterestBasis.choices, blank=True,
        help_text=_("As the lease says. PHAEMA works out the interest on overdue rent for you to check and charge."))
    interest_margin_pct = models.DecimalField(
        _("interest rate or margin (%)"), max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
        help_text=_("The margin over base rate (e.g. 4 for base rate plus 4%), or the fixed yearly rate."))
    interest_grace_days = models.PositiveSmallIntegerField(
        _("interest if unpaid after (days)"), default=0,
        help_text=_("Interest runs from the due date if the rent is still unpaid this many days after it (often "
                    "14 or 21). 0: from the due date in every case."))
    arrears_referral = models.CharField(
        _("arrears passed to"), max_length=10, choices=ArrearsReferral.choices, blank=True,
        help_text=_("Set when the debt has been passed to external debt collectors or to legal."))
    arrears_referred_on = models.DateField(_("date passed over"), null=True, blank=True)
    arrears_referral_reference = models.CharField(_("their reference"), max_length=60, blank=True)

    # Terms
    repairing = models.CharField(_("repairing obligation"), max_length=20, choices=Repairing.choices, blank=True)
    repair_details = models.TextField(
        _("who repairs and decorates what"), blank=True,
        help_text=_("For example: tenant decorates inside every 5 years; council keeps the roof and main walls; "
                    "tenant services the heating and holds the gas and electrical certificates."))
    insurance = models.CharField(_("insurance"), max_length=20, choices=Insurance.choices, blank=True)
    service_charge_payable = models.BooleanField(_("service charge payable"), default=False)
    permitted_use = models.CharField(_("permitted use"), max_length=255, blank=True)
    alienation = models.TextField(_("assignment and subletting"), blank=True)
    assignment_terms = models.CharField(_("assignment"), max_length=10, choices=AlienationTerms.choices, blank=True)
    underletting_terms = models.CharField(_("underletting"), max_length=10, choices=AlienationTerms.choices,
                                          blank=True)
    dealings_with_part = models.BooleanField(_("dealings with part allowed"), default=False,
                                             help_text=_("Tick if part of the premises may be assigned or underlet."))
    aga_on_assignment = models.BooleanField(
        _("guarantee by the outgoing tenant (AGA) on assignment"), default=False,
        help_text=_("Tick if the lease lets the landlord require an authorised guarantee agreement."))
    headlease = models.ForeignKey(
        "self", verbose_name=_("headlease"), null=True, blank=True, on_delete=models.SET_NULL,
        related_name="underleases",
        help_text=_("For an underlease: the superior lease it is granted out of, where PHAEMA holds it (for example "
                    "the lease the council holds, for property it lets on)."))
    alterations = models.TextField(_("alterations and reinstatement"), blank=True)
    special_rights = models.TextField(_("special rights"), blank=True,
                                      help_text=_("For example parking spaces, rights of way, telecoms access."))
    notes = models.TextField(_("notes"), blank=True)

    class Meta:
        ordering = ["reference"]
        verbose_name = _("lease or licence")
        verbose_name_plural = _("leases and licences")

    def __str__(self):
        return f"{self.reference} {self.counterparty}"

    def get_absolute_url(self):
        return reverse("leases:detail", args=[self.pk])

    def clean(self):
        super().clean()
        if self.term_end and self.term_start and self.term_end < self.term_start:
            raise ValidationError({"term_end": _("The expiry date must be after the term start.")})
        if self.guarantor_id and self.guarantor_id == self.counterparty_id:
            raise ValidationError({"guarantor": _("The guarantor cannot be the same party as the tenant.")})
        if self.next_review_date and self.review_basis == self.ReviewBasis.NONE:
            raise ValidationError({"review_basis": _("Choose a review basis, or remove the next review date.")})
        if (self.index_cap_pct is not None and self.index_collar_pct is not None
                and self.index_collar_pct > self.index_cap_pct):
            raise ValidationError({"index_collar_pct": _("The collar cannot be more than the cap.")})
        if self.ifrs16_lease_end and self.term_start and self.ifrs16_lease_end < self.term_start:
            raise ValidationError({"ifrs16_lease_end": _("The IFRS 16 lease term must end after it starts.")})
        if self.interest_basis and self.interest_margin_pct is None:
            raise ValidationError({"interest_margin_pct": _("Enter the margin or rate for interest on late rent.")})
        if self.arrears_referred_on and not self.arrears_referral:
            raise ValidationError({"arrears_referral": _("Choose who the arrears were passed to, or remove the date.")})

    INDEX_BASES = ("rpi", "cpi", "cpih")

    @property
    def is_index_linked(self):
        return self.review_basis in self.INDEX_BASES

    @property
    def has_billing_contact(self):
        """True when the surveyor has set a billing contact different from the tenant's main contact."""
        return any((self.billing_contact_name, self.billing_email, self.billing_phone, self.billing_address))

    def save(self, *args, **kwargs):
        """A change of tenant ends the sharing of every document with the tenant: what was shared with the former
        tenant is not for the new one until staff share it again."""
        fields = kwargs.get("update_fields")
        moved = (self.pk and (fields is None or {"counterparty", "counterparty_id"} & set(fields))
                 and Lease.objects.filter(pk=self.pk).exclude(counterparty_id=self.counterparty_id).exists())
        super().save(*args, **kwargs)
        if moved:
            from apps.core.audit import audited_update

            audited_update(self.documents.filter(shared_with_tenant=True), shared_with_tenant=False)

    @property
    def billing(self):
        """Who rent demands go to: the billing contact where set, otherwise the tenant's main contact.
        Each detail falls back on its own, so a billing email alone keeps the tenant's address."""
        party = self.counterparty
        return {
            "name": self.billing_contact_name or party.contact_name,
            "email": self.billing_email or party.email,
            "phone": self.billing_phone or party.phone,
            "address": self.billing_address or party.address,
        }

    def insurance_certificate(self):
        """The latest insurance certificate held with the documents, if any."""
        docs = [d for d in self.documents.all() if d.document_type == LeaseDocument.DocumentType.INSURANCE]
        return max(docs, key=lambda d: (d.document_date or date.min, d.pk), default=None)

    @property
    def is_let_out(self):
        return self.direction == self.Direction.OUT

    @property
    def term_description(self):
        """Length of the term, e.g. a lease from 25 March 2020 to 24 March 2030 is "10 years"."""
        if not self.term_end:
            return _("Periodic / no fixed expiry")
        end = self.term_end + timedelta(days=1)
        months = (end.year - self.term_start.year) * 12 + end.month - self.term_start.month
        if end.day < self.term_start.day:
            months -= 1
        years, rem = divmod(max(months, 0), 12)
        parts = []
        if years:
            parts.append(ngettext("%(n)s year", "%(n)s years", years) % {"n": years})
        if rem:
            parts.append(ngettext("%(n)s month", "%(n)s months", rem) % {"n": rem})
        return " ".join(parts) or _("Less than a month")

    def key_dates(self, today=None):
        """Upcoming and recent key dates, sorted, as (date, label, kind) tuples."""
        today = today or date.today()
        dates = []
        if self.next_review_date:
            dates.append((self.next_review_date, _("Rent review"), "review"))
        for b in self.breaks.all():
            who = b.get_exercisable_by_display().lower()
            dates.append((b.break_date, _("Break option (%(who)s)") % {"who": who}, "break"))
            if b.notice_deadline:
                dates.append((b.notice_deadline, _("Last date to serve break notice (%(who)s)") % {"who": who}, "notice"))
        for o in self.options.all():
            if o.exercise_by:
                who = o.get_exercisable_by_display().lower()
                dates.append((o.exercise_by, _("Last date: %(option)s (%(who)s)") % {
                    "option": o.get_option_type_display().lower(), "who": who}, "option"))
        if self.rent_free_until:
            dates.append((self.rent_free_until, _("Rent-free period ends"), "rent_start"))
        if self.term_end:
            dates.append((self.term_end, _("Contractual expiry"), "expiry"))
        return sorted(dates, key=lambda d: d[0])


class Dealing(TimeStampedModel):
    """A dealing with an agreement: an assignment, underlease, charge or sharing arrangement, from the application to
    completion. A completed assignment changes the tenant on the agreement; the former tenant stays in the history."""

    class Kind(models.TextChoices):
        ASSIGNMENT = "assignment", _("Assignment")
        UNDERLEASE = "underlease", _("Underlease")
        SHARING = "sharing", _("Sharing occupation")
        CHARGE = "charge", _("Charge or mortgage")
        CHANGE_OF_CONTROL = "control", _("Change of control of the tenant")
        OTHER = "other", _("Other")

    class Status(models.TextChoices):
        PROPOSED = "proposed", _("Applied for")
        CONSENTED = "consented", _("Consent given")
        COMPLETED = "completed", _("Completed")
        REFUSED = "refused", _("Refused")
        WITHDRAWN = "withdrawn", _("Withdrawn")
        ENDED = "ended", _("Ended")

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name="dealings", verbose_name=_("agreement"))
    kind = models.CharField(_("dealing"), max_length=12, choices=Kind.choices)
    status = models.CharField(_("status"), max_length=10, choices=Status.choices, default=Status.PROPOSED)
    from_party = models.ForeignKey(
        Party, verbose_name=_("tenant (assignor or underlandlord)"), null=True, blank=True, on_delete=models.PROTECT,
        related_name="dealings_from", help_text=_("Filled in from the agreement when left blank."))
    to_party = models.ForeignKey(
        Party, verbose_name=_("assignee, undertenant or chargee"), null=True, blank=True, on_delete=models.PROTECT,
        related_name="dealings_to")
    guarantor = models.ForeignKey(
        Party, verbose_name=_("guarantor for the new tenant"), null=True, blank=True, on_delete=models.PROTECT,
        related_name="dealing_guarantees")
    aga = models.BooleanField(
        _("outgoing tenant gave an AGA"), default=False,
        help_text=_("The former tenant guarantees the new tenant under an authorised guarantee agreement, so stays "
                    "liable until the next assignment."))
    premises = models.CharField(_("premises"), max_length=255, blank=True,
                                help_text=_("Leave blank for the whole; describe the part otherwise."))
    consent_on = models.DateField(_("consent given"), null=True, blank=True)
    completed_on = models.DateField(_("completed"), null=True, blank=True)
    term_start = models.DateField(_("underlease from"), null=True, blank=True)
    term_end = models.DateField(_("underlease to"), null=True, blank=True)
    annual_rent = models.DecimalField(_("underlease rent a year (£)"), max_digits=12, decimal_places=2, null=True,
                                      blank=True, validators=[MinValueValidator(0)])
    underlease = models.ForeignKey(
        Lease, verbose_name=_("underlease record"), null=True, blank=True, on_delete=models.SET_NULL,
        related_name="dealing_records", help_text=_("Where the underlease is also an agreement in PHAEMA."))
    case = models.ForeignKey("cases.Case", verbose_name=_("consent case"), null=True, blank=True,
                             on_delete=models.SET_NULL, related_name="dealings")
    licence = models.ForeignKey("LeaseDocument", verbose_name=_("licence or deed"), null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="dealings")
    notes = models.TextField(_("notes"), blank=True)

    class Meta:
        ordering = ["lease", "-completed_on", "-created_at"]
        verbose_name = _("dealing")
        verbose_name_plural = _("dealings")

    def __str__(self):
        who = f" to {self.to_party}" if self.to_party_id else ""
        return f"{self.get_kind_display()}{who} ({self.get_status_display().lower()})"

    def get_absolute_url(self):
        return self.lease.get_absolute_url() + "#dealings"

    def clean(self):
        super().clean()
        if self.status == self.Status.COMPLETED and not self.to_party_id and self.kind != self.Kind.CHANGE_OF_CONTROL:
            raise ValidationError({"to_party": _("Say who the dealing is with before recording it as completed.")})
        if self.term_start and self.term_end and self.term_end < self.term_start:
            raise ValidationError({"term_end": _("The underlease must end after it starts.")})
        if self.underlease_id and self.underlease_id == self.lease_id:
            raise ValidationError({"underlease": _("An agreement cannot be its own underlease.")})

    def save(self, *args, **kwargs):
        if not self.from_party_id and self.lease_id:
            self.from_party_id = self.lease.counterparty_id
        super().save(*args, **kwargs)

    @property
    def is_open(self):
        return self.status in (self.Status.PROPOSED, self.Status.CONSENTED)


class DepositEntry(TimeStampedModel):
    """Money in or out of a tenant's rent deposit. The balance held is worked out from these entries."""

    class Kind(models.TextChoices):
        RECEIVED = "received", _("Deposit received")
        TOP_UP = "top_up", _("Topped up by the tenant")
        INTEREST = "interest", _("Interest added")
        DRAWDOWN = "drawdown", _("Drawn down by the council")
        INTEREST_PAID = "interest_paid", _("Interest paid to the tenant")
        RETURNED = "returned", _("Returned to the tenant")

    IN = (Kind.RECEIVED, Kind.TOP_UP, Kind.INTEREST)

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name="deposit_entries")
    date = models.DateField(_("date"))
    kind = models.CharField(_("what happened"), max_length=14, choices=Kind.choices)
    amount = models.DecimalField(_("amount (£)"), max_digits=12, decimal_places=2,
                                 validators=[MinValueValidator(Decimal("0.01"))])
    reference = models.CharField(_("reference"), max_length=60, blank=True,
                                 help_text=_("For example the bank or finance reference."))
    notes = models.CharField(_("notes"), max_length=255, blank=True,
                             help_text=_("For a drawdown, what it paid for (for example the March quarter's rent)."))

    class Meta:
        ordering = ["lease", "date", "pk"]
        verbose_name = _("deposit entry")
        verbose_name_plural = _("rent deposit account")

    def __str__(self):
        return f"{self.get_kind_display()} £{self.amount} on {self.date:%d %b %Y}"

    def get_absolute_url(self):
        return self.lease.get_absolute_url() + "#deposit"

    @property
    def signed(self):
        return self.amount if self.kind in self.IN else -self.amount


def deposit_account(lease, since=None):
    """(entries with a running balance, balance held). The balance can never be shown below zero silently: a
    negative balance means more was paid out than was held."""
    rows, balance = [], Decimal("0")
    for entry in lease.deposit_entries.all():
        if since and entry.date < since:
            continue  # a former tenant's (the tenant portal)
        balance += entry.signed
        rows.append((entry, balance))
    return rows, balance


class BreakOption(TimeStampedModel):
    class ExercisableBy(models.TextChoices):
        TENANT = "tenant", _("Tenant only")
        LANDLORD = "landlord", _("Landlord only")
        EITHER = "either", _("Either party")

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name="breaks")
    break_date = models.DateField(_("break date"))
    exercisable_by = models.CharField(_("exercisable by"), max_length=10, choices=ExercisableBy.choices)
    notice_months = models.PositiveSmallIntegerField(_("notice (months)"), null=True, blank=True)
    conditions = models.TextField(_("conditions"), blank=True,
                                  help_text=_("e.g. rent paid up to date, vacant possession."))

    class Meta:
        ordering = ["break_date"]
        verbose_name = _("break option")
        verbose_name_plural = _("break options")

    def __str__(self):
        return f"Break {self.break_date:%d %b %Y} ({self.get_exercisable_by_display()})"

    def get_absolute_url(self):
        return self.lease.get_absolute_url()

    @property
    def notice_deadline(self) -> date | None:
        if not self.notice_months:
            return None
        year, month = self.break_date.year, self.break_date.month - self.notice_months
        while month < 1:
            month += 12
            year -= 1
        from calendar import monthrange

        day = min(self.break_date.day, monthrange(year, month)[1])
        return date(year, month, day)


class LeaseOption(TimeStampedModel):
    """An option in the agreement other than a break: to renew, extend, purchase, or a right of first refusal."""

    class OptionType(models.TextChoices):
        RENEW = "renew", _("Option to renew")
        EXTEND = "extend", _("Option to extend the term")
        PURCHASE = "purchase", _("Option to purchase")
        FIRST_REFUSAL = "first_refusal", _("Right of first refusal or pre-emption")
        MORE_SPACE = "more_space", _("Option to take more space")
        OTHER = "other", _("Other option")

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name="options")
    option_type = models.CharField(_("option"), max_length=20, choices=OptionType.choices)
    exercisable_by = models.CharField(_("exercisable by"), max_length=10, choices=BreakOption.ExercisableBy.choices,
                                      default=BreakOption.ExercisableBy.TENANT)
    exercise_from = models.DateField(_("can be exercised from"), null=True, blank=True)
    exercise_by = models.DateField(
        _("must be exercised by"), null=True, blank=True,
        help_text=_("The last date to exercise the option or serve notice of it. PHAEMA adds an event for it."))
    notice_months = models.PositiveSmallIntegerField(_("notice (months)"), null=True, blank=True)
    terms = models.TextField(_("terms and conditions"), blank=True,
                             help_text=_("For example the new term and rent for a renewal, or the price for a "
                                         "purchase, and any conditions such as no breach of covenant."))

    class Meta:
        ordering = ["exercise_by", "pk"]
        verbose_name = _("option")
        verbose_name_plural = _("options (renew, purchase and others)")

    def __str__(self):
        text = self.get_option_type_display()
        return f"{text} by {self.exercise_by:%d %b %Y}" if self.exercise_by else text

    def get_absolute_url(self):
        return self.lease.get_absolute_url()


def _lease_document_path(instance, filename):
    return f"leases/{instance.lease_id}/{uuid.uuid4().hex}.pdf"


class LeaseDocument(TimeStampedModel):
    """A PDF held against an agreement: the lease itself, licences, variations, memoranda and notices."""

    class DocumentType(models.TextChoices):
        LEASE = "lease", _("Lease or licence (signed copy)")
        COUNTERPART = "counterpart", _("Counterpart")
        VARIATION = "variation", _("Deed of variation")
        LICENCE_ASSIGN = "licence_assign", _("Licence to assign or underlet")
        LICENCE_ALTER = "licence_alter", _("Licence for alterations")
        RENT_REVIEW = "rent_review", _("Rent review memorandum")
        SCHEDULE = "schedule", _("Schedule of condition")
        NOTICE = "notice", _("Notice (e.g. section 25 or 26, break)")
        HEADS_OF_TERMS = "heads", _("Heads of terms")
        INSURANCE = "insurance", _("Insurance certificate")
        OTHER = "other", _("Other document")

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name="documents")
    document_type = models.CharField(_("document type"), max_length=20, choices=DocumentType.choices)
    file = models.FileField(_("PDF file"), upload_to=_lease_document_path, validators=[validate_pdf],
                            help_text=_("PDF up to 25 MB."))
    original_filename = models.CharField(_("original file name"), max_length=255, blank=True, editable=False)
    description = models.CharField(_("description"), max_length=200, blank=True)
    document_date = models.DateField(_("document date"), null=True, blank=True)
    review_date = models.DateField(
        _("date for review"), null=True, blank=True, db_index=True,
        help_text=_("When the document should next be looked at, for example when an insurance certificate "
                    "runs out. Shown on the dashboard as it comes due."))
    shared_with_tenant = models.BooleanField(
        _("shared with the tenant"), default=False,
        help_text=_("Tenants with a portal account can see and download this document."))
    portal_account = models.ForeignKey("portal.PortalAccount", on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name="lease_documents", editable=False,
                                       verbose_name=_("sent by (tenant portal)"))

    class Meta:
        ordering = ["document_type", "-document_date"]
        verbose_name = _("lease document")
        verbose_name_plural = _("lease documents")

    def __str__(self):
        return self.description or self.get_document_type_display()

    def get_absolute_url(self):
        return self.lease.get_absolute_url()

    def save(self, *args, **kwargs):
        if self.file and not getattr(self.file, "_committed", True):
            self.original_filename = self.file.name.rsplit("/", 1)[-1][:255]
        super().save(*args, **kwargs)

    def review_rag(self, today=None):
        """(colour, label) for the review date, or None if there is none."""
        if not self.review_date:
            return None
        days = (self.review_date - (today or date.today())).days
        if days < 0:
            return ("red", _("Review overdue"))
        if days <= 90:
            return ("orange", _("Review within 3 months"))
        if days <= 183:
            return ("yellow", _("Review within 6 months"))
        return ("green", _("Review later"))


class RentScheduleEntry(TimeStampedModel):
    """The rent payable from a date: the initial rent, review outcomes, fixed steps and variations.

    The lease's current annual rent is always the entry in force today; future entries
    (stepped rents) take effect automatically on their date.
    """

    class Reason(models.TextChoices):
        INITIAL = "initial", _("Initial rent")
        REVIEW = "review", _("Rent review")
        STEP = "step", _("Fixed step")
        INDEXATION = "index", _("Index-linked increase")
        VARIATION = "variation", _("Variation or concession")
        RENEWAL = "renewal", _("Lease renewal")

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name="rent_schedule")
    effective_from = models.DateField(_("effective from"))
    annual_rent = models.DecimalField(_("annual rent (£)"), max_digits=12, decimal_places=2,
                                      validators=[MinValueValidator(0)])
    reason = models.CharField(_("reason"), max_length=20, choices=Reason.choices)
    notes = models.CharField(_("notes"), max_length=255, blank=True)

    class Meta:
        ordering = ["lease", "effective_from"]
        constraints = [models.UniqueConstraint(fields=["lease", "effective_from"], name="one_rent_per_date")]
        verbose_name = _("rent schedule entry")
        verbose_name_plural = _("rent schedule")

    def __str__(self):
        return f"£{self.annual_rent:,.2f} from {self.effective_from:%d %b %Y}"

    def get_absolute_url(self):
        return self.lease.get_absolute_url()


class LeaseEvent(TimeStampedModel):
    """Something that must be done by a date: generated from the lease, or added by hand."""

    class EventType(models.TextChoices):
        REVIEW = "review", _("Rent review")
        BREAK_NOTICE = "notice", _("Break notice deadline")
        BREAK = "break", _("Break date")
        EXPIRY = "expiry", _("Lease expiry")
        OPTION = "option", _("Option deadline")
        RENT_START = "rent_start", _("Rent-free period ends")
        OTHER = "other", _("Other (added by hand)")

    class Status(models.TextChoices):
        OPEN = "open", _("To do")
        IN_PROGRESS = "in_progress", _("In progress")
        DONE = "done", _("Completed")
        LAPSED = "lapsed", _("Lapsed / not used")

    # Recording what happened on these needs the right on the person's surveyor level.
    OUTCOMES = (EventType.REVIEW, EventType.BREAK_NOTICE, EventType.BREAK, EventType.EXPIRY, EventType.OPTION)

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name="events")
    event_type = models.CharField(_("event"), max_length=20, choices=EventType.choices)
    title = models.CharField(_("title"), max_length=200, blank=True)
    due_date = models.DateField(_("due date"), db_index=True)
    status = models.CharField(_("status"), max_length=20, choices=Status.choices, default=Status.OPEN)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name=_("assigned to"), null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="lease_events")
    source = models.CharField(
        max_length=60, blank=True, editable=False,
        help_text=_("What generated this event, e.g. 'review' or 'break:12'. Blank for events added by hand."),
    )
    completed_on = models.DateField(_("completed on"), null=True, blank=True)
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
                                     on_delete=models.SET_NULL, related_name="+")
    outcome = models.TextField(_("outcome and notes"), blank=True)
    estimated_rental_value = models.DecimalField(
        _("estimated rental value (£ a year)"), max_digits=12, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
        help_text=_("The surveyor's estimate of the market rent, for a rent review or a lease renewal."))

    class Meta:
        ordering = ["due_date", "pk"]
        verbose_name = _("lease event")
        verbose_name_plural = _("lease events")

    @property
    def changes_agreement(self):
        return self.event_type in self.OUTCOMES

    def __str__(self):
        return f"{self.display_title} – {self.lease.reference} ({self.due_date:%d %b %Y})"

    def get_absolute_url(self):
        return reverse("leases:event", args=[self.pk])

    @property
    def display_title(self):
        return self.title or self.get_event_type_display()

    @property
    def is_open(self):
        return self.status in (self.Status.OPEN, self.Status.IN_PROGRESS)

    @property
    def takes_erv(self):
        """Rent reviews and expiries (renewals) carry an estimated rental value."""
        return self.event_type in (self.EventType.REVIEW, self.EventType.EXPIRY)

    @property
    def time_of_essence(self):
        return self.event_type == self.EventType.REVIEW and self.lease.time_of_essence

    @property
    def erv_uplift(self):
        """The estimated rental value less the current rent, or None."""
        if self.estimated_rental_value is None:
            return None
        return self.estimated_rental_value - self.lease.annual_rent

    def days_to_go(self, today=None):
        return (self.due_date - (today or date.today())).days

    def rag(self, today=None):
        """(colour, label) for the status tag."""
        if not self.is_open:
            return ("grey", self.get_status_display())
        days = self.days_to_go(today)
        if days < 0:
            return ("red", _("Overdue"))
        if days <= 90:
            return ("orange", _("Due within 3 months"))
        if days <= 183:
            return ("yellow", _("Due within 6 months"))
        return ("green", _("Later"))


class ReminderLog(models.Model):
    """Which reminders have been sent, so nobody is emailed twice for the same thing."""

    event = models.ForeignKey(LeaseEvent, on_delete=models.CASCADE, related_name="reminders")
    stage = models.CharField(max_length=20)  # e.g. "90" days before, or "overdue-2026-W45"
    sent_to = models.EmailField()
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["event", "stage", "sent_to"], name="one_reminder_per_stage")]


def _new_token():
    return secrets.token_urlsafe(24)


class CalendarFeed(models.Model):
    """A private web address for a user's key dates, for Outlook or any calendar app."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="calendar_feed")
    token = models.CharField(max_length=64, unique=True, default=_new_token)
    include_all = models.BooleanField(default=False, help_text=_("Include everyone's dates, not just mine."))
    kinds = models.JSONField(
        default=list, blank=True,
        help_text=_("Which kinds of date to include (see apps.core.keydates.KINDS). Empty means lease events only, "
                    "as before this choice existed."))
    created_at = models.DateTimeField(auto_now_add=True)

    def regenerate(self):
        self.token = _new_token()
        self.save(update_fields=["token"])
