# SPDX-License-Identifier: AGPL-3.0-or-later
"""PHAEMA's security model: three roles, set up as Django groups.

Administrators  can view and change everything, manage users, import data and change settings.
Surveyors       can view everything, and change the properties they manage (and those
                properties' photos, leases and boundaries). They can add properties, which
                become theirs, and add leases on their own properties.
Contributors    can view everything, and add notes, documents and correspondence to the cases
                they are added to (for example the legal team). They change nothing else.
Viewers         can view everything and change nothing.

Superusers (created with ./phaema.sh admin) can do everything. A signed-in user who is in
none of these groups can see nothing until an administrator gives them a role.
"""
from django.contrib.auth.models import Group, Permission

ADMINISTRATORS = "Administrators"
SURVEYORS = "Surveyors"
CONTRIBUTORS = "Contributors"
VIEWERS = "Viewers"
ROLES = (ADMINISTRATORS, SURVEYORS, CONTRIBUTORS, VIEWERS)

PHAEMA_APPS = ("core", "connectors", "properties", "leases", "ledger", "servicecharges", "cases", "maintenance", "compliance", "valuations", "documents", "projects", "strategy", "space", "energy")

# Permissions held by each role, as "app_label.codename". Object-level rules (only your
# own properties) are applied on top of these by can_edit().
SURVEYOR_PERMISSIONS = {
    "properties.add_property", "properties.change_property",
    "properties.add_propertyphoto", "properties.change_propertyphoto", "properties.delete_propertyphoto",
    "properties.add_propertyplan", "properties.change_propertyplan", "properties.delete_propertyplan",
    "properties.add_propertycost", "properties.change_propertycost", "properties.delete_propertycost",
    # Estates strategy: surveyors record asset strategies and suitability for the properties they manage.
    "properties.add_assetstrategy", "properties.view_assetstrategy",
    "properties.add_suitabilityassessment", "properties.view_suitabilityassessment",
    "leases.add_lease", "leases.change_lease",
    "leases.add_breakoption", "leases.change_breakoption", "leases.delete_breakoption",
    "leases.add_leaseoption", "leases.change_leaseoption", "leases.delete_leaseoption",
    "leases.add_party", "leases.change_party",
    "leases.add_leasedocument", "leases.change_leasedocument", "leases.delete_leasedocument",
    "leases.add_leaseevent", "leases.change_leaseevent",
    "leases.add_rentscheduleentry", "leases.change_rentscheduleentry", "leases.delete_rentscheduleentry",
    "leases.add_dealing", "leases.change_dealing", "leases.delete_dealing",
    "leases.add_depositentry", "leases.change_depositentry", "leases.delete_depositentry",
    "cases.add_case", "cases.change_case", "cases.add_agentinstruction", "cases.change_agentinstruction",
    "maintenance.add_job", "maintenance.change_job", "maintenance.add_jobdocument",
    "maintenance.add_component", "maintenance.change_component",
    "maintenance.add_plannedtask", "maintenance.change_plannedtask",
    "compliance.add_requirement", "compliance.change_requirement", "compliance.add_certificate",
    "compliance.add_action", "compliance.change_action", "compliance.add_buildingdocument",
    "compliance.add_buildingsafety", "compliance.change_buildingsafety",
    # Space and costing: surveyors record spaces, who occupies them, headcount and public use.
    # The occupiers list and the use measures are administrators' (Edit records).
    "space.add_space", "space.change_space", "space.delete_space",
    "space.add_occupation", "space.change_occupation", "space.delete_occupation",
    "space.add_headcount", "space.change_headcount", "space.delete_headcount",
    "space.add_usefigure", "space.change_usefigure", "space.delete_usefigure",
    # Costs: surveyors with the space costs module open (for example finance officers) enter them.
    "space.add_buildingcost", "space.change_buildingcost", "space.delete_buildingcost",
    "space.add_costsharing", "space.change_costsharing",
    "space.add_fixedshare", "space.change_fixedshare", "space.delete_fixedshare",
    # Energy and carbon: surveyors with the module open (for example energy officers) record meters and use.
    "energy.add_meter", "energy.change_meter",
    "energy.add_meterreading", "energy.change_meterreading", "energy.delete_meterreading",
    "energy.add_consumption", "energy.change_consumption", "energy.delete_consumption",
    "energy.add_energymeasure", "energy.change_energymeasure",
}
ADMIN_EXTRA = {
    "auth.view_user", "auth.add_user", "auth.change_user",
    "auth.view_group",
}


def _perms(names):
    found = []
    for name in names:
        app, codename = name.split(".")
        found.extend(Permission.objects.filter(content_type__app_label=app, codename=codename))
    return found


def ensure_roles(**kwargs):
    """Create or refresh the three groups and their permissions. Safe to run repeatedly."""
    view_all = Permission.objects.filter(content_type__app_label__in=PHAEMA_APPS, codename__startswith="view_")
    all_phaema = Permission.objects.filter(content_type__app_label__in=PHAEMA_APPS)

    viewers, _ = Group.objects.get_or_create(name=VIEWERS)
    viewers.permissions.set(view_all)

    contributors, _ = Group.objects.get_or_create(name=CONTRIBUTORS)
    contributors.permissions.set(view_all)

    surveyors, _ = Group.objects.get_or_create(name=SURVEYORS)
    surveyors.permissions.set(list(view_all) + _perms(SURVEYOR_PERMISSIONS))

    admins, _ = Group.objects.get_or_create(name=ADMINISTRATORS)
    admins.permissions.set(list(all_phaema) + _perms(ADMIN_EXTRA))


def _group_names(user):
    if not hasattr(user, "_phaema_groups"):
        user._phaema_groups = set(user.groups.values_list("name", flat=True)) if user.pk else set()
    return user._phaema_groups


def role_of(user):
    """The user's highest role name, or None."""
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return ADMINISTRATORS
    names = _group_names(user)
    return next((r for r in ROLES if r in names), None)


def is_administrator(user):
    return role_of(user) == ADMINISTRATORS


def is_surveyor(user):
    return role_of(user) == SURVEYORS


def has_role(user):
    return role_of(user) is not None


def manages(user, prop):
    return prop is not None and prop.managing_surveyor_id == user.pk


CONTACT_FIELDS = ("email", "phone", "address")


def can_edit_contact(user, party):
    """Can this user change where a party's letters, emails and rent demands go? Any surveyor can for most parties,
    but for a tenant with a live agreement only a surveyor who manages one of their properties, or an administrator."""
    if not can_edit(user, party) or is_administrator(user) or party.pk is None:
        return can_edit(user, party)
    from apps.leases.models import Lease

    live = Lease.objects.filter(counterparty=party, direction=Lease.Direction.OUT,
                                status__in=(Lease.Status.CURRENT, Lease.Status.HOLDING_OVER))
    return not live.exists() or live.filter(properties__managing_surveyor=user).exists()


def can_edit(user, obj):
    """Can this user change this particular record?"""
    role = role_of(user)
    if role == ADMINISTRATORS:
        return True
    if role != SURVEYORS or obj is None:
        return False
    from apps.leases.models import BreakOption, Lease, LeaseDocument, LeaseEvent, LeaseOption, Party, RentScheduleEntry
    from apps.properties.models import Property, PropertyPhoto, PropertyPlan

    if isinstance(obj, Property):
        return manages(user, obj)
    if isinstance(obj, (PropertyPhoto, PropertyPlan)):
        return manages(user, obj.property)
    if isinstance(obj, Lease):
        return obj.pk is None or obj.properties.filter(managing_surveyor=user).exists()
    if isinstance(obj, (BreakOption, LeaseOption, LeaseDocument, LeaseEvent, RentScheduleEntry)):
        return can_edit(user, obj.lease)
    if isinstance(obj, Party):
        return True  # shared; changes are in the audit trail. See can_edit_contact for the email, phone and address
    from apps.maintenance.models import Component, Job, JobDocument, PlannedTask

    if isinstance(obj, (Component, PlannedTask)):
        return obj.pk is None or manages(user, obj.property)
    if isinstance(obj, Job):
        return obj.pk is None or manages(user, obj.property) or obj.owner_id == user.pk
    if isinstance(obj, JobDocument):
        return can_edit(user, obj.job)
    from apps.compliance.models import Action, BuildingDocument, BuildingSafety, Certificate, Requirement

    if isinstance(obj, (Requirement, BuildingDocument, BuildingSafety)):
        return obj.pk is None or manages(user, obj.property)
    if isinstance(obj, Certificate):
        return can_edit(user, obj.requirement)
    if isinstance(obj, Action):
        return can_edit(user, obj.certificate)
    from apps.space.models import Headcount, Occupation, Space, UseFigure

    if isinstance(obj, (Space, Occupation, Headcount, UseFigure)):
        return obj.pk is None or manages(user, obj.building)
    return False  # titles, documents, INSPIRE parcels and settings are for administrators


def sync_staff_status(user):
    """Administrators and surveyors use 'Edit records' (the admin site), so they need staff status."""
    if user.is_superuser:
        return
    user.__dict__.pop("_phaema_groups", None)
    staff = bool(_group_names(user) & {ADMINISTRATORS, SURVEYORS})
    if user.is_staff != staff:
        user.is_staff = staff
        user.save(update_fields=["is_staff"])


def administrators_only(view):
    """View decorator: signed-in Administrators only."""
    from functools import wraps

    from django.contrib.auth.decorators import login_required
    from django.core.exceptions import PermissionDenied

    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not is_administrator(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return login_required(wrapped)
