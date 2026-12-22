# SPDX-License-Identifier: AGPL-3.0-or-later
"""Who can see and change a project.

See:        everyone with a role, except confidential projects, which only administrators, the lead and the team see.
Create:     administrators and surveyors.
Manage:     administrators, the lead, and team members whose role lets them change records (Surveyors).
Contribute: anyone who can manage, plus any team member (for example a legal contributor): notes and documents.
"""
from django.db.models import Q

from apps.core.roles import ADMINISTRATORS, SURVEYORS, has_role, is_administrator, role_of


def visible(user, qs=None):
    from .models import Project

    qs = qs if qs is not None else Project.objects.all()
    if not has_role(user):
        return qs.none()
    if is_administrator(user):
        return qs
    return qs.filter(Q(confidential=False) | Q(lead=user) | Q(members__user=user)).distinct()


def can_see(user, project):
    if not has_role(user):
        return False
    return (not project.confidential or is_administrator(user) or project.lead_id == user.pk
            or project.members.filter(user=user).exists())


def can_create(user):
    return role_of(user) in (ADMINISTRATORS, SURVEYORS)


def is_member(user, project):
    return project.lead_id == user.pk or project.members.filter(user=user).exists()


def can_manage(user, project):
    if is_administrator(user):
        return True
    return role_of(user) == SURVEYORS and is_member(user, project)


def can_contribute(user, project):
    return can_manage(user, project) or (has_role(user) and is_member(user, project))


def is_finance(user):
    """Finance staff: in an access area that opens the rent ledger in full or allows finance actions (Finance)."""
    from apps.core.access import areas

    return has_role(user) and any(a.finance_actions or "ledger" in (a.modules or []) for a in areas(user))


def can_see_budget(user, project):
    """The budget: administrators, the lead and team, and finance staff."""
    return can_see(user, project) and (is_administrator(user) or is_member(user, project) or is_finance(user))


def can_edit_budget(user, project):
    from apps.core.access import can_do_finance

    return can_see(user, project) and (can_manage(user, project) or can_do_finance(user))


def project_for(user, record):
    """The project a case, job or valuation belongs to, if this person may see it (else None)."""
    project = getattr(record, "project", None)
    return project if project is not None and can_see(user, project) else None


def budgets_visible(user):
    """Projects whose budget this person may see (can_see_budget, as a queryset)."""
    projects = visible(user)
    if is_administrator(user) or is_finance(user):
        return projects
    return projects.filter(Q(lead=user) | Q(members__user=user))


def audit_shown(user):
    """A Q for change log entries: those about projects, only where this person may see the project (its budget lines,
    only where they may see the budget). Entries about a record since deleted are matched by the project named when
    it was created; where that is not known they are left out."""
    from django.contrib.contenttypes.models import ContentType
    from django.db.models import CharField
    from django.db.models.functions import Cast

    from apps.core.audit import registered_models
    from apps.core.models import AuditEntry

    from .models import BudgetLine, BudgetYear, Project, ProjectType

    def ids(qs):
        return qs.annotate(_id=Cast("pk", CharField())).values("_id")

    seen, budgets = visible(user), budgets_visible(user)
    q = ~Q(content_type__app_label="projects")
    for model in registered_models("projects"):
        kind = ContentType.objects.get_for_model(model)
        if model is ProjectType:
            q |= Q(content_type=kind)
        elif model is Project:
            q |= Q(content_type=kind, object_id__in=ids(seen))
        elif model is BudgetYear:
            q |= Q(content_type=kind, object_id__in=ids(BudgetYear.objects.filter(line__project__in=budgets)))
        else:
            allowed = budgets if model is BudgetLine else seen
            made = AuditEntry.objects.filter(
                content_type=kind, action=AuditEntry.Action.CREATE,
                changes__project__1__in=[str(pk) for pk in allowed.values_list("pk", flat=True)])
            live = model._default_manager
            q |= Q(content_type=kind) & (
                Q(object_id__in=ids(live.filter(project__in=allowed)))
                | (Q(object_id__in=made.values("object_id")) & ~Q(object_id__in=ids(live.all()))))
    return q
