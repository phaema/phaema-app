# SPDX-License-Identifier: AGPL-3.0-or-later
"""Search across PHAEMA, and the matching that the list pages share.

Every word typed must appear somewhere in the record, in any order, so "unit 5 riverside" finds "Unit 5, Riverside
Way". References match without their leading zeros ("DL-4" finds DL-0004) and postcodes without their space. The search
page shows only kinds of record the person can open; what they typed is not kept."""
import re

from django.contrib.auth.decorators import login_required
from django.db.models import BooleanField, Case, F, Q, Value, When
from django.db.models.functions import Replace
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _

from .access import can_use

SHOWN = 8  # of each kind; "See all" opens the list with the same words
LEAST = 2  # characters

POSTCODE = re.compile(r"^([A-Z]{1,2}\d[A-Z\d]?)(\d[A-Z]{2})$", re.I)
SHORT_REFERENCE = re.compile(r"^([A-Z]{1,12})-(\d{1,9})$", re.I)
NUMBERED = re.compile(r"^(CAS|JOB|PRJ)-(\d{4})-(\d{1,6})(?:/.*)?$", re.I)

PROPERTY = ("reference", "name", "address_line_1", "address_line_2", "town", "postcode", "parent__name")
LEASE = ("reference", "counterparty__name", "premises_description",
         *(f"properties__{field}" for field in PROPERTY[:-1]))
PARTY = ("name", "contact_name", "email")
CASE = ("title", "applicant_reference", "lease__reference", "party__name", "lease__counterparty__name",
        "property__reference", "property__name")
JOB = ("title", "po_number", "property__reference", "property__name", "contractor__name")
PROJECT = ("name", "description", "site_address")
EVENT = ("title", "lease__reference", "lease__counterparty__name", "lease__properties__reference",
         "lease__properties__name")


def tidy(text):
    return " ".join((text or "").replace("\x00", "").split())[:100]


def words(text, *fields):
    """Q for records where every word is in at least one of the fields."""
    found = Q()
    parts = []
    for word in tidy(text).replace(",", " ").split()[:8]:
        postcode = POSTCODE.match(word)
        parts += postcode.groups() if postcode else [word]
    if not parts:
        return Q(pk__in=[])
    for word in parts:
        short, anywhere = SHORT_REFERENCE.match(word), Q()
        for field in fields:
            anywhere |= Q(**{f"{field}__icontains": word})
            if short and field.endswith("reference"):
                anywhere |= Q(**{f"{field}__iregex": rf"^{short[1]}-0*{int(short[2])}$"})
        found &= anywhere
    return found


def number(text, kind):
    """Q for a case, job or project by its number: "44", "CAS-0044" or the whole reference."""
    text = tidy(text).upper()
    whole = NUMBERED.match(text)
    if whole:
        return Q(year=int(whole[2]), number=int(whole[3])) if whole[1] == kind else Q()
    text = text.removeprefix(f"{kind}-")
    return Q(number=int(text)) if re.fullmatch(r"\d{1,6}", text) else Q()


def properties(text):
    joined = tidy(text).replace(" ", "")
    return words(text, *PROPERTY) | Q(uprn=joined) | Q(titles__title_number__iexact=joined)


def leases(text):
    return words(text, *LEASE)


def parties(qs, text):
    text = tidy(text)
    match = words(text, *PARTY) | Q(company_number__iexact=text) | Q(finance_customer_ref__iexact=text)
    digits = re.sub(r"[\s()+-]", "", text)
    if digits.isdigit() and len(digits) >= 6:  # a phone number, however it was spaced
        qs = qs.alias(digits=Replace(F("phone"), Value(" "), Value("")))
        match |= Q(digits__contains=digits)
    return qs.filter(match)


def _exactly(text):
    """Order the record with exactly this reference before the others."""
    return Case(When(reference__iexact=text, then=Value(False)), default=Value(True), output_field=BooleanField())


def _group(title, matched, order, row, more):
    """`matched` may repeat a record, because of its joins; the outer query does not."""
    found = matched.model._default_manager.filter(pk__in=matched.order_by().values("pk"))
    total = found.count()
    return {"title": title, "total": total, "rows": [row(x) for x in found.order_by(*order)[:SHOWN]],
            "more": more if total > SHOWN else ""}


def everything(user, text):
    """Groups of results, in the order people look for them. Empty groups are left out."""
    from apps.cases.models import Case as CaseRecord
    from apps.leases.events import LIVE
    from apps.leases.models import Lease, Party
    from apps.projects import rules
    from apps.projects.models import Project
    from apps.properties.models import Property

    text = tidy(text)

    def more(name, **extra):
        return f"{reverse(name)}?{urlencode({'q': text, **extra})}"

    def lease_row(x):
        return {"url": x.get_absolute_url(), "name": f"{x.reference} {x.counterparty.name}",
                "detail": [x.get_agreement_type_display(), "; ".join(p.name for p in x.properties.all()[:3])],
                "tag": "" if x.status in LIVE else x.get_status_display()}

    live = Case(When(status__in=LIVE, then=Value(False)), default=Value(True), output_field=BooleanField())
    closed = Case(When(status="closed", then=Value(True)), default=Value(False), output_field=BooleanField())
    groups = [
        _group(_("Properties"), Property.objects.filter(properties(text)), (_exactly(text), "reference"),
               lambda x: {"url": x.get_absolute_url(), "name": f"{x.reference} {x.name}",
                          "detail": [x.get_property_type_display(), x.address], "tag": ""},
               more("properties:list")),
        _group(_("Leases and licences"), Lease.objects.filter(leases(text)), (_exactly(text), live, "reference"),
               lease_row, more("leases:list")),
        _group(_("Tenants and other parties"), parties(Party.objects.all(), text), ("name",),
               lambda x: {"url": x.get_absolute_url(), "name": x.name,
                          "detail": [x.get_party_type_display(), x.contact_name, x.phone], "tag": ""},
               more("leases:parties")),
        _group(_("Cases"), CaseRecord.objects.filter(words(text, *CASE) | number(text, "CAS")),
               (closed, "-year", "-number"),
               lambda x: {"url": x.get_absolute_url(), "name": x.display_reference, "detail": [x.title],
                          "tag": "" if x.is_open else _("Closed")},
               more("cases:list", status="all")),
    ]
    if can_use(user, "maintenance"):
        from apps.maintenance.models import Job

        finished = Case(When(status__in=Job.OPEN, then=Value(False)), default=Value(True), output_field=BooleanField())
        groups.append(_group(
            _("Repair jobs"), Job.objects.filter(words(text, *JOB) | number(text, "JOB")),
            (finished, "-year", "-number"),
            lambda x: {"url": x.get_absolute_url(), "name": x.reference,
                       "detail": [x.title, x.property.name], "tag": "" if x.is_open else x.get_status_display()},
            more("maintenance:jobs", status="all")))
    groups.append(_group(
        _("Projects"), rules.visible(user, Project.objects.all()).filter(words(text, *PROJECT) | number(text, "PRJ")),
        ("-year", "-number"),
        lambda x: {"url": x.get_absolute_url(), "name": x.display_reference, "detail": [x.name], "tag": ""},
        more("projects:list", status="all")))
    return [group for group in groups if group["total"]]


def by_reference(user, text):
    """The one record with exactly this reference, or None."""
    from apps.cases.models import Case as CaseRecord
    from apps.leases.models import Lease
    from apps.maintenance.models import Job
    from apps.projects import rules
    from apps.projects.models import Project
    from apps.properties.models import Property

    text = tidy(text)
    whole = NUMBERED.match(text)
    if whole:
        kind = whole[1].upper()
        qs = {"CAS": CaseRecord.objects.all(), "PRJ": rules.visible(user, Project.objects.all()),
              "JOB": Job.objects.all() if can_use(user, "maintenance") else Job.objects.none()}[kind]
        found = list(qs.filter(number(text, kind))[:2])
    else:
        found = [x for model in (Property, Lease) for x in model.objects.filter(reference__iexact=text)[:2]]
    return found[0] if len(found) == 1 else None


@login_required
def find(request):
    text = tidy(request.GET.get("q"))
    ready = len(text) >= LEAST
    if ready:
        record = by_reference(request.user, text)
        if record is not None:
            return redirect(record)
    return render(request, "core/find.html", {
        "find_text": text, "too_short": bool(text) and not ready, "searched": ready,
        "groups": everything(request.user, text) if ready else []})
