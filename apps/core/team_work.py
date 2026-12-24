# SPDX-License-Identifier: AGPL-3.0-or-later
"""Giving out a team's work: a surveyor whose level allows it passes open cases, tasks, events and repairs between the
people they supervise (and themselves). Moving whole properties, or anyone else's work, stays with administrators in
Hand over work. Each kind of work, and who may receive it, comes from handover.py."""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from . import handover
from .access import can_use, chain
from .levels import may
from .roles import is_administrator

KINDS = ("cases", "case_tasks", "lease_events", "jobs")
MOST = 200  # of each kind on the page


def team(user):
    """Everyone they supervise, directly or not, who can still sign in. Not themselves."""
    return get_user_model().objects.filter(pk__in=chain(user), is_active=True).order_by(
        "first_name", "last_name", "username")


def may_give(user):
    return may(user, "can_give_work") and (is_administrator(user) or team(user).exists())


def _kinds(user):
    return [i for i in handover.items() if i.key in KINDS and (not i.module or can_use(user, i.module))]


def _movable(item, user, holder):
    """Their open work of this kind. Owning a case opens its confidential notes, so a case that has some is passed on
    only by its owner or an administrator, as on the case itself."""
    qs = item.records(holder)
    if item.key == "cases" and not is_administrator(user) and holder != user:
        qs = qs.exclude(pk__in=qs.filter(notes__confidential=True).values("pk"))
    return qs


def _label(item, record):
    if item.key == "cases":
        return record.display_reference, record.title, record.target_date, record.get_absolute_url()
    if item.key == "case_tasks":
        return record.case.display_reference, record.description, record.due_date, record.case.get_absolute_url()
    if item.key == "lease_events":
        return record.lease.reference, record.display_title, record.due_date, record.get_absolute_url()
    return record.reference, record.title, record.target_date, record.get_absolute_url()


RELATED = {"cases": ("case_type",), "case_tasks": ("case",), "lease_events": ("lease",), "jobs": ()}


@login_required
def give_work(request):
    user = request.user
    if not may_give(user):
        raise PermissionDenied
    people = [user, *team(user)]
    source = request.POST if request.method == "POST" else request.GET

    def pick(name):
        return next((p for p in people if str(p.pk) == source.get(name, "")), None)

    holder = pick("person")
    if source.get("person") and holder is None:
        raise PermissionDenied
    kinds = _kinds(user)
    if request.method == "POST" and holder is not None:
        to, chosen = pick("to"), set(request.POST.getlist("work"))
        if to is None or to == holder:
            messages.error(request, _("Choose who to give the work to."))
        elif not chosen:
            messages.error(request, _("Tick the work to give them."))
        else:
            moved, refused = 0, []
            with transaction.atomic():
                for item in kinds:
                    ids = [w.split(":", 1)[1] for w in chosen if w.startswith(f"{item.key}:")]
                    ids = [i for i in ids if i.isdecimal() and len(i) < 19]
                    if not ids:
                        continue
                    if to not in handover.receivers(item):
                        refused.append(str(item.label).lower())
                        continue
                    for record in _movable(item, user, holder).filter(pk__in=ids):
                        item.apply(record, holder, to)
                        moved += 1
            name = to.get_full_name() or to.username
            if moved:
                messages.success(request, ngettext("%(n)s item given to %(name)s.", "%(n)s items given to %(name)s.",
                                                   moved) % {"n": moved, "name": name})
            if refused:
                messages.error(request, _("%(name)s cannot take: %(what)s. They need to be a surveyor or administrator "
                                          "whose access areas include it.") % {"name": name, "what": ", ".join(refused)})
            return redirect(reverse("give-work") + f"?person={holder.pk}")
    groups, held_back = [], 0
    if holder is not None:
        for item in kinds:
            qs = _movable(item, user, holder)
            if item.key == "cases":
                held_back = item.records(holder).count() - qs.count()
            rows = [(f"{item.key}:{r.pk}", *_label(item, r)) for r in qs.select_related(*RELATED[item.key])[:MOST]]
            if rows:
                groups.append((item, rows))
    return render(request, "core/give_work.html", {
        "people": people, "holder": holder, "others": [p for p in people if p != holder], "groups": groups,
        "held_back": held_back})
