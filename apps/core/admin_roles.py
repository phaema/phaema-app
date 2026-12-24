# SPDX-License-Identifier: AGPL-3.0-or-later
"""Apply PHAEMA's roles inside 'Edit records' (the Django admin)."""
from django.core.exceptions import ValidationError

from apps.core.access import opens_app
from apps.core.roles import can_edit, is_administrator


class RoleAdminMixin:
    """Records a user may view but not change open read-only.

    For records that belong to a property, an agreement or another record, set `belongs_to` to that field's name.
    Surveyors can then add them only where they may change what they belong to, and cannot move them elsewhere. A test
    checks that every kind of record a surveyor can add has either `belongs_to` or a reason not to."""

    belongs_to = ""

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        name, user = self.belongs_to, request.user
        if not name or is_administrator(user):
            return form

        def check(self):
            parent = self.cleaned_data.get(name)
            if parent is not None and not can_edit(user, parent):
                raise ValidationError("You can only add this to a property you manage, or to an agreement or record on "
                                      "one.")
            return parent

        return type("SurveyorRecordForm", (form,), {f"clean_{name}": check})

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (obj is None or can_edit(request.user, obj))

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and (obj is None or can_edit(request.user, obj))


class RoleInlineMixin:
    """Inline rows (photos, breaks) follow the record they belong to."""

    def _parent_ok(self, request, obj):
        return obj is None or can_edit(request.user, obj)

    def has_add_permission(self, request, obj=None):
        return super().has_add_permission(request, obj) and self._parent_ok(request, obj)

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and self._parent_ok(request, obj)

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and self._parent_ok(request, obj)


class AdministratorOnlyEditingMixin:
    """List-page bulk editing (e.g. assigning surveyors) is for administrators only."""

    def get_changelist_instance(self, request):
        cl = super().get_changelist_instance(request)
        if not is_administrator(request.user):
            cl.list_editable = ()
        return cl


class ModuleAdminMixin:
    """For every page of an optional module in Edit records: the person must be able to open the whole module, as for
    the module's own pages. The role alone is not enough. Put this first in the class's bases."""

    def _opens(self, request):
        return opens_app(request.user, self.opts.app_label)

    def has_module_permission(self, request):
        return self._opens(request) and super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        return self._opens(request) and super().has_view_permission(request, obj)

    def has_add_permission(self, request, *args):
        return self._opens(request) and super().has_add_permission(request, *args)

    def has_change_permission(self, request, obj=None):
        return self._opens(request) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return self._opens(request) and super().has_delete_permission(request, obj)


class ProjectFieldMixin:
    """For records that can belong to a project: only projects the person may see are offered, and a confidential
    project already on the record is left off the page (and kept when the record is saved)."""

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "project":
            from apps.projects.rules import visible

            kwargs["queryset"] = visible(request.user)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def get_fieldsets(self, request, obj=None):
        from apps.projects.rules import can_see

        sets = super().get_fieldsets(request, obj)
        if obj is None or obj.project_id is None or can_see(request.user, obj.project):
            return sets
        return [(name, {**options, "fields": [f for f in options["fields"] if f != "project"]})
                for name, options in sets]
