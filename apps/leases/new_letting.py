# SPDX-License-Identifier: AGPL-3.0-or-later
"""Add a letting: one page with what every agreement needs, in the order a surveyor reads it.

The property and tenant, the term, the rent and its review, who repairs, insures and pays for what, and a copy of the
agreement. Everything rarer (options, deposits, index terms, dealings) is added afterwards with Edit this agreement.
Questions about liabilities must be answered, but "Not known yet" is an answer. Agreements the council holds as tenant
are added on the full form."""
import re
from datetime import date

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.core.files import images_to_pdf, validate_image, validate_pdf
from apps.core.levels import may
from apps.core.roles import is_administrator, role_of
from apps.properties.models import Property

from .events import LIVE
from .forms import DateInput
from .models import BreakOption, Lease, LeaseDocument, Party
from .workflow import add_months

CHOOSE = ("", gettext_lazy("Choose"))
UNKNOWN = ("unknown", gettext_lazy("Not known yet"))
YES_NO = [CHOOSE, ("yes", gettext_lazy("Yes")), ("no", gettext_lazy("No"))]
MAX_PAGES = 30  # photographed pages of one agreement


class ManyFiles(forms.ClearableFileInput):
    allow_multiple_selected = True


class PagesField(forms.FileField):
    """One PDF, or photos or scans of the pages, which become one PDF."""

    widget = ManyFiles

    def __init__(self, **kwargs):
        super().__init__(required=False, **kwargs)
        self.widget.attrs["accept"] = ".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"

    def clean(self, data, initial=None):
        files = [super(PagesField, self).clean(f, initial) for f in data or []]
        if not files:
            return None
        if len(files) == 1 and not files[0].name.lower().endswith((".jpg", ".jpeg", ".png")):
            if files[0].name.lower().endswith((".doc", ".docx", ".odt", ".rtf")):
                raise forms.ValidationError(_("This is a word processor file. Save it as a PDF and choose that."))
            validate_pdf(files[0])
            return files[0]
        if any(not f.name.lower().endswith((".jpg", ".jpeg", ".png")) for f in files):
            raise forms.ValidationError(_("Choose one PDF, or photos of the pages, not a mixture."))
        if len(files) > MAX_PAGES:
            raise forms.ValidationError(_("Choose up to %(n)s photos.") % {"n": MAX_PAGES})
        for f in files:
            validate_image(f)
        joined = images_to_pdf(files)
        validate_pdf(joined)
        return joined


def suggested_reference():
    """The next number after the agreement added last, if its reference ends in one (DL-0041 gives DL-0042)."""
    last = Lease.objects.order_by("-pk").values_list("reference", flat=True).first()
    found = re.match(r"^(.*?)(\d{1,9})$", last or "")
    if not found:
        return ""
    stem, digits = found.groups()
    taken = {r.upper() for r in Lease.objects.filter(reference__istartswith=stem).values_list("reference", flat=True)}
    number = int(digits) + 1
    while f"{stem}{number:0{len(digits)}d}".upper() in taken:
        number += 1
    return f"{stem}{number:0{len(digits)}d}"[:30]


def premises_for(user):
    qs = Property.objects.filter(disposed_on__isnull=True).only("reference", "name").order_by("reference")
    return qs if is_administrator(user) else qs.filter(managing_surveyor=user)


class LettingForm(forms.ModelForm):
    premises = forms.ModelChoiceField(
        label=gettext_lazy("Property"), queryset=Property.objects.none(),
        help_text=gettext_lazy("If the agreement covers more than one, choose the main one and add the others "
                               "afterwards."))
    who = forms.ChoiceField(choices=[("held", gettext_lazy("Someone PHAEMA already holds")),
                                     ("new", gettext_lazy("Someone new"))], widget=forms.RadioSelect, initial="held",
                            label=gettext_lazy("Who is the tenant?"))
    tenant = forms.ModelChoiceField(label=gettext_lazy("Tenant"), queryset=Party.objects.none(), required=False)
    new_name = forms.CharField(label=gettext_lazy("Tenant's name"), max_length=200, required=False,
                               help_text=gettext_lazy("As it appears in the agreement."))
    new_type = forms.ChoiceField(label=gettext_lazy("Type of tenant"), required=False,
                                 choices=[CHOOSE, *Party.PartyType.choices])
    new_number = forms.CharField(label=gettext_lazy("Company number"), max_length=10, required=False)
    new_contact = forms.CharField(label=gettext_lazy("Contact name"), max_length=200, required=False)
    new_email = forms.EmailField(label=gettext_lazy("Email"), required=False)
    new_phone = forms.CharField(label=gettext_lazy("Phone"), max_length=30, required=False)
    new_address = forms.CharField(label=gettext_lazy("Correspondence address"), required=False,
                                  widget=forms.Textarea(attrs={"rows": 3}))
    status = forms.ChoiceField(label=gettext_lazy("Has it been completed?"), choices=[
        CHOOSE, ("current", gettext_lazy("Yes, it is signed and current")),
        ("proposed", gettext_lazy("No, terms are proposed or agreed"))])
    break_date = forms.DateField(label=gettext_lazy("First break date"), required=False, widget=DateInput(),
                                 help_text=gettext_lazy("Leave blank if there is no break. Add later breaks and any "
                                                        "conditions afterwards."))
    break_by = forms.ChoiceField(label=gettext_lazy("Who can break"), required=False,
                                 choices=[CHOOSE, *BreakOption.ExercisableBy.choices])
    break_notice = forms.IntegerField(label=gettext_lazy("Break notice (months)"), required=False, min_value=0,
                                      max_value=60)
    vat = forms.ChoiceField(label=gettext_lazy("Is VAT charged on the rent?"), choices=YES_NO)
    repairing = forms.ChoiceField(label=gettext_lazy("Repairs"),
                                  choices=[CHOOSE, *Lease.Repairing.choices, UNKNOWN],
                                  help_text=gettext_lazy("PHAEMA uses this to say who pays for a repair, and whose "
                                                         "job each safety check is."))
    insurance = forms.ChoiceField(label=gettext_lazy("Buildings insurance"),
                                  choices=[CHOOSE, *Lease.Insurance.choices, UNKNOWN])
    service_charge = forms.ChoiceField(label=gettext_lazy("Does the tenant pay a service charge?"), choices=YES_NO)
    rates = forms.ChoiceField(label=gettext_lazy("Who pays the business rates?"), choices=[
        CHOOSE, ("tenant", gettext_lazy("The tenant, on top of the rent")),
        ("council", gettext_lazy("The council: the rent includes them"))])
    agreement_file = PagesField(
        label=gettext_lazy("Copy of the agreement"),
        help_text=gettext_lazy("A PDF up to 25 MB, or photos or scans of the pages (JPEG or PNG) in page order, which "
                               "PHAEMA joins into one PDF. For proposed terms, add the heads of terms."))
    no_copy = forms.BooleanField(label=gettext_lazy("I do not have a copy yet"), required=False)
    schedule_file = PagesField(
        label=gettext_lazy("Schedule of condition"),
        help_text=gettext_lazy("If the repairs are limited by one. A PDF, or photos."))

    class Meta:
        model = Lease
        fields = ("premises_description", "guarantor", "reference", "agreement_type", "status", "lease_date",
                  "term_start", "term_end", "security_of_tenure", "annual_rent", "rent_frequency", "rent_free_until",
                  "deposit", "review_basis", "review_interval_years", "next_review_date", "time_of_essence",
                  "repairing", "repair_details", "insurance", "permitted_use", "assignment_terms",
                  "underletting_terms", "alterations")
        widgets = {name: DateInput() for name in ("lease_date", "term_start", "term_end", "rent_free_until",
                                                  "next_review_date")} | {
            name: forms.Textarea(attrs={"rows": 3}) for name in ("repair_details", "alterations")}

    SECTIONS = (
        (gettext_lazy("The property and the tenant"), "", ("premises", "premises_description", "who", "guarantor")),
        (gettext_lazy("The agreement"), "",
         ("agreement_type", "status", "reference", "lease_date", "term_start", "term_end", "security_of_tenure",
          "break_date", "break_by", "break_notice")),
        (gettext_lazy("Rent and review"), "",
         ("annual_rent", "rent_frequency", "vat", "rent_free_until", "deposit", "review_basis",
          "review_interval_years", "next_review_date", "time_of_essence")),
        (gettext_lazy("Repairs and other responsibilities"),
         gettext_lazy("What the agreement says about who does, and who pays for, what."),
         ("repairing", "repair_details", "schedule_file", "insurance", "service_charge", "rates")),
        (gettext_lazy("Use, assignment and alterations"), "",
         ("permitted_use", "assignment_terms", "underletting_terms", "alterations")),
        (gettext_lazy("Copy of the agreement"), "", ("agreement_file", "no_copy")),
    )
    TENANT = ("new_name", "new_type", "new_number", "new_contact", "new_email", "new_phone", "new_address")

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["premises"].queryset = premises_for(user)
        self.fields["tenant"].queryset = Party.objects.only("name")
        self.fields["guarantor"].queryset = Party.objects.only("name")
        for name in ("agreement_type", "security_of_tenure", "rent_frequency", "review_basis"):  # asked, not assumed
            self.fields[name].choices = [CHOOSE, *(c for c in self.fields[name].choices if c[0])]
            self.initial[name] = ""
        for name in ("tenant", "new_name", "new_type", "annual_rent", "agreement_file"):
            self.fields[name].asked = True  # needed, depending on another answer, so not marked "optional"
        for field in self.fields.values():
            if isinstance(field, forms.ChoiceField) and not isinstance(field, forms.ModelChoiceField):
                field.error_messages["required"] = _("Choose an answer.")
        self.initial.setdefault("reference", suggested_reference())
        self.initial["annual_rent"] = self.initial["status"] = None
        self.fields["annual_rent"].required = False
        self.fields["annual_rent"].label = _("Annual rent (£)")
        self.fields["annual_rent"].help_text = _("Before VAT. If the rent is stepped, the first year's: add the steps "
                                                 "afterwards.")
        self.fields["term_end"].label = _("Term end")
        self.fields["next_review_date"].help_text = _("If blank, PHAEMA counts from the term start.")

    def sections(self):
        return [(title, intro, [self[name] for name in names]) for title, intro, names in self.SECTIONS]

    def new_tenant(self):
        return [self[name] for name in self.TENANT]

    def problems(self):
        """(where to go, label, message) in the order of the page, for the summary at the top."""
        order = [n for _title, _intro, names in self.SECTIONS for n in names]
        at = order.index("who") + 1
        order[at:at] = ["tenant", *self.TENANT]
        return [(f"id_{n}_0" if n == "who" else f"id_{n}", self[n].label, e) for n in order for e in self[n].errors]

    def clean_repairing(self):
        return "" if self.cleaned_data["repairing"] == "unknown" else self.cleaned_data["repairing"]

    def clean_insurance(self):
        return "" if self.cleaned_data["insurance"] == "unknown" else self.cleaned_data["insurance"]

    def clean(self):
        data = super().clean()
        self._clean_tenant(data)
        self._clean_rent(data)
        self._clean_break(data)
        start, end = data.get("term_start"), data.get("term_end")
        if data.get("rent_free_until") and start and data["rent_free_until"] < start:
            self.add_error("rent_free_until", _("This must be on or after the term start."))
        if not data.get("agreement_file") and "agreement_file" not in self.errors and not data.get("no_copy"):
            self.add_error("agreement_file", _("Choose the file, or tick that you do not have a copy yet."))
        if data.get("next_review_date") and end and data["next_review_date"] > end:
            self.add_error("next_review_date", _("This is after the term ends."))
        return data

    def _clean_tenant(self, data):
        if data.get("who") != "new":
            if not data.get("tenant") and "tenant" not in self.errors:
                self.add_error("tenant", _("Choose the tenant, or choose \"Someone new\"."))
            elif data.get("guarantor") and data["guarantor"] == data.get("tenant"):
                self.add_error("guarantor", _("The guarantor cannot be the same party as the tenant."))
            return
        name = " ".join((data.get("new_name") or "").split())
        data["new_name"] = name
        if not name:
            self.add_error("new_name", _("Enter the tenant's name."))
        elif Party.objects.filter(name__iexact=name).exists():
            self.add_error("new_name", _("PHAEMA already holds a party with this name. Choose them from the list, or "
                                         "if this is someone else, add something to tell them apart."))
        if not data.get("new_type"):
            self.add_error("new_type", _("Choose the type of tenant."))

    def _clean_rent(self, data):
        rent, frequency = data.get("annual_rent"), data.get("rent_frequency")
        peppercorn = frequency == Lease.RentFrequency.PEPPERCORN
        if rent is None and "annual_rent" not in self.errors:
            if peppercorn:
                data["annual_rent"] = 0
            else:
                self.add_error("annual_rent", _("Enter the rent. If there is none, choose \"Peppercorn / no rent\"."))
        elif rent and peppercorn:
            self.add_error("rent_frequency", _("Choose how often the rent is paid, or remove the rent."))
        basis, every, following = (data.get(n) for n in ("review_basis", "review_interval_years", "next_review_date"))
        if basis == Lease.ReviewBasis.NONE and every:
            self.add_error("review_interval_years", _("Choose how the rent is reviewed, or leave this blank."))
        elif basis and basis not in (Lease.ReviewBasis.NONE, Lease.ReviewBasis.TURNOVER) and not following:
            if every and data.get("term_start"):
                following, today = add_months(data["term_start"], 12 * every), date.today()
                while following < today:  # an agreement that started some years ago
                    following = add_months(following, 12 * every)
                if not data.get("term_end") or following < data["term_end"]:
                    data["next_review_date"] = following
            elif not every and "review_interval_years" not in self.errors and "next_review_date" not in self.errors:
                self.add_error("next_review_date", _("Enter the next review date, or how often the rent is reviewed."))

    def _clean_break(self, data):
        when, who, notice = data.get("break_date"), data.get("break_by"), data.get("break_notice")
        if not when:
            if (who or notice) and "break_date" not in self.errors:
                self.add_error("break_date", _("Enter the break date, or leave the other break answers blank."))
            return
        if not who:
            self.add_error("break_by", _("Choose who can break."))
        if (data.get("term_start") and when <= data["term_start"]) or (data.get("term_end") and when > data["term_end"]):
            self.add_error("break_date", _("The break date must be within the term."))

    @transaction.atomic
    def record(self):
        data, lease = self.cleaned_data, self.instance
        tenant = data.get("tenant")
        if data["who"] == "new":
            tenant = Party(name=data["new_name"], party_type=data["new_type"], company_number=data["new_number"],
                           contact_name=data["new_contact"], email=data["new_email"], phone=data["new_phone"],
                           address=data["new_address"])
            tenant.save()
        lease.counterparty = tenant
        lease.direction = Lease.Direction.OUT
        lease.vat_chargeable = data["vat"] == "yes"
        lease.service_charge_payable = data["service_charge"] == "yes"
        lease.rates_excluded = data["rates"] == "tenant"
        lease.save()
        lease.properties.add(data["premises"])
        if data.get("break_date"):
            BreakOption.objects.create(lease=lease, break_date=data["break_date"], exercisable_by=data["break_by"],
                                       notice_months=data["break_notice"])
        Kind = LeaseDocument.DocumentType
        proposed = lease.status == Lease.Status.PROPOSED
        self._file(data["agreement_file"], Kind.HEADS_OF_TERMS if proposed else Kind.LEASE, lease.lease_date)
        self._file(data["schedule_file"], Kind.SCHEDULE, None)
        if not proposed:
            premises = Property.objects.get(pk=data["premises"].pk)
            if premises.occupation == Property.Occupation.VACANT:
                premises.occupation = Property.Occupation.LET
                premises.save()
                self.now_let = premises
        return lease

    now_let = None

    def _file(self, file, kind, dated):
        if not file:
            return
        doc = LeaseDocument(lease=self.instance, document_type=kind, file=file, document_date=dated,
                            description=str(LeaseDocument.DocumentType(kind).label))
        doc.full_clean()
        doc.save()


@login_required
def new_letting(request):
    if role_of(request.user) is None or not request.user.has_perm("leases.add_lease") \
            or not may(request.user, "can_change_agreements"):
        raise PermissionDenied
    initial = {"premises": request.GET.get("property", "")} if request.GET.get("property", "").isdecimal() else {}
    form = LettingForm(request.POST or None, request.FILES or None, user=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        lease = form.record()
        done = [_("%(ref)s added. Check it below. Use Edit this agreement for anything else, such as more premises, "
                  "options or stepped rents.") % {"ref": lease.reference}]
        if form.now_let:
            done.append(_("%(p)s was recorded as vacant and is now let.") % {"p": form.now_let})
        messages.success(request, " ".join(done))
        to_do = []
        others = Lease.objects.filter(properties=form.cleaned_data["premises"], direction=Lease.Direction.OUT,
                                      status__in=LIVE).exclude(pk=lease.pk).values_list("reference", flat=True)
        if others and lease.status in LIVE:
            to_do.append(_("The property also has %(refs)s, still live: if this letting replaces it, record when it "
                           "ended.") % {"refs": ", ".join(others[:5])})
        if lease.is_index_linked:
            to_do.append(_("Add the index, base month and any cap or collar, so PHAEMA can work out the new rent."))
        if not form.cleaned_data["agreement_file"]:
            to_do.append(_("No copy of the agreement is held yet: add it under Documents."))
        if to_do:
            messages.warning(request, " ".join([_("Still to do."), *to_do]))
        return redirect(lease)
    return render(request, "leases/letting_new.html", {"form": form, "choose_again": bool(request.FILES)})
