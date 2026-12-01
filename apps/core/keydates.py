# SPDX-License-Identifier: AGPL-3.0-or-later
"""Key dates for calendars: each person's subscribable feed (iCalendar) and the council's shared Outlook calendar
(Microsoft 365 stage 3) are both built from this one list.

Kinds of date:
    events       open lease events (reviews, breaks, expiries, options, notices)
    cases        target decision dates of open cases
    compliance   certificate renewals and remedial actions (compliance module)
    maintenance  planned maintenance and job target dates (maintenance module)
    documents    lease documents' review dates

For a person, "mine" means what is assigned to them, the cases they own and, for dates kept against a property,
the properties they manage; include_all gives everything they can see. Optional modules are only included for
people who can open them. With person=None (the shared calendar) everything switched on is included.
"""
from dataclasses import dataclass
from datetime import date

from django.db.models import OuterRef, Q, Subquery

KINDS = {
    "events": "Lease events",
    "cases": "Case target dates",
    "compliance": "Certificate renewals and remedial actions",
    "maintenance": "Planned maintenance and job target dates",
    "documents": "Document reviews",
}


@dataclass(frozen=True)
class KeyDate:
    key: str        # stable and unique: the same record always gives the same key
    on: date
    title: str
    detail: str
    path: str       # the page in PHAEMA, without the host
    kind: str


def _module(person, module):
    from . import access

    if person is None:
        return access.switched_on(module)
    return access.can_use(person, module)


def key_dates(person=None, include_all=False, kinds=None, since=None, until=None, limit=5000):
    """Key dates, earliest first. since and until, when given, bound the dates; open items from before `since` are
    left out too, so a shared calendar does not fill with old overdue entries. A person's own feed has no bounds."""
    kinds = set(kinds or KINDS)
    mine = person is not None and not include_all

    def window(qs, field):
        if until:
            qs = qs.filter(**{f"{field}__lte": until})
        return qs.filter(**{f"{field}__gte": since}) if since else qs

    found = []
    if "events" in kinds:
        from apps.leases import workflow
        from apps.leases.models import LeaseEvent

        qs = window(LeaseEvent.objects.filter(status__in=workflow.OPEN), "due_date")
        if mine:
            qs = qs.filter(assigned_to=person)
        for e in qs.select_related("lease", "lease__counterparty")[:limit]:
            found.append(KeyDate(f"event-{e.pk}", e.due_date,
                                 f"{e.display_title}: {e.lease.counterparty.name} ({e.lease.reference})",
                                 e.get_status_display(), e.get_absolute_url(), "events"))
    if "cases" in kinds:
        from apps.cases.models import Case

        qs = window(Case.objects.filter(status=Case.Status.OPEN, target_date__isnull=False, decision_on__isnull=True),
                    "target_date")
        if mine:
            qs = qs.filter(owner=person)
        for c in qs.select_related("case_type")[:limit]:
            found.append(KeyDate(f"case-{c.pk}", c.target_date, f"Target date: {c.reference} {c.title}",
                                 str(c.case_type), c.get_absolute_url(), "cases"))
    if "compliance" in kinds and _module(person, "compliance"):
        from apps.compliance.models import Action, Certificate, Requirement

        latest = Certificate.objects.filter(requirement=OuterRef("pk")).order_by("-issued_on", "-pk")
        reqs = (Requirement.objects.filter(active=True)
                .annotate(renew_on=Subquery(latest.values("expires_on")[:1])).filter(renew_on__isnull=False))
        reqs = window(reqs, "renew_on")
        actions = window(Action.objects.filter(done_on__isnull=True), "due_on")
        if mine:
            reqs = reqs.filter(property__managing_surveyor=person)
            actions = actions.filter(certificate__requirement__property__managing_surveyor=person)
        for r in reqs.select_related("property", "kind")[:limit]:
            found.append(KeyDate(f"renewal-{r.pk}-{r.renew_on:%Y%m%d}", r.renew_on,
                                 f"{r.kind} runs out: {r.property.reference} {r.property.name}",
                                 r.get_responsible_display(), r.get_absolute_url(), "compliance"))
        for a in actions.select_related("certificate__requirement__property")[:limit]:
            prop = a.certificate.requirement.property
            found.append(KeyDate(f"action-{a.pk}", a.due_on, f"Remedial action due: {prop.reference} {a.description}",
                                 a.get_priority_display(), a.get_absolute_url(), "compliance"))
    if "maintenance" in kinds and _module(person, "maintenance"):
        from apps.maintenance.models import Job, PlannedTask

        tasks = window(PlannedTask.objects.filter(active=True), "next_due")
        jobs = window(Job.objects.filter(status__in=Job.OPEN, target_date__isnull=False), "target_date")
        if mine:
            tasks = tasks.filter(property__managing_surveyor=person)
            jobs = jobs.filter(owner=person)
        for t in tasks.select_related("property")[:limit]:
            found.append(KeyDate(f"task-{t.pk}-{t.next_due:%Y%m%d}", t.next_due,
                                 f"{t.title}: {t.property.reference} {t.property.name}", "Planned maintenance",
                                 t.get_absolute_url(), "maintenance"))
        for j in jobs.select_related("property")[:limit]:
            found.append(KeyDate(f"job-{j.pk}", j.target_date, f"Job due: {j.reference} {j.title}",
                                 f"{j.property.reference} {j.property.name}", j.get_absolute_url(), "maintenance"))
    if "documents" in kinds:
        from apps.leases.models import LeaseDocument

        qs = window(LeaseDocument.objects.filter(review_date__isnull=False), "review_date")
        if mine:
            qs = qs.filter(Q(lease__properties__managing_surveyor=person)).distinct()
        for d in qs.select_related("lease")[:limit]:
            found.append(KeyDate(f"document-{d.pk}", d.review_date,
                                 f"Document review: {d.lease.reference} {d.get_document_type_display()}",
                                 d.description, d.lease.get_absolute_url() + "#documents", "documents"))
    found.sort(key=lambda k: (k.on, k.key))
    return found[:limit]
