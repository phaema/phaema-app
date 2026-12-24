# SPDX-License-Identifier: AGPL-3.0-or-later
"""User administration: administrators manage users and roles, but only superusers can grant superuser powers."""
from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from django.contrib.auth.models import Group
from django.db import models

from apps.core.models import AccessArea, StaffProfile, SurveyorLevel, supervisor_of

from .roles import ADMINISTRATORS, CONTRIBUTORS, ROLES, SURVEYORS, VIEWERS, role_of

AREAS_HELP = ("Which optional modules this person can open. Everyone with a role can use properties, leases, events, "
              "cases and documents. The role still decides what they can change.")


ROLE_HELP = {ADMINISTRATORS: "can change everything, and manages people and settings",
             SURVEYORS: "can change the properties they manage",
             CONTRIBUTORS: "can work on the cases they are named on",
             VIEWERS: "can only look"}


class _AreasMixin(forms.Form):
    access_areas = forms.ModelMultipleChoiceField(
        queryset=AccessArea.objects.all(), required=False, widget=forms.CheckboxSelectMultiple,
        label="Access areas", help_text=AREAS_HELP)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["access_areas"].label_from_instance = (
            lambda a: f"{a.name}: {', '.join(a.module_names()) or 'core only'}"
                      f"{'; rent and service charges for their own patch' if a.own_patch_finance else ''}"
                      f"{'; can raise rent and credit notes' if a.finance_actions else ''}")
        if self.instance and self.instance.pk:
            self.fields["access_areas"].initial = list(self.instance.access_areas.all())


class RoleField(forms.ModelChoiceField):
    """One role from a list. Django keeps it as a group, and a user can have several, so this reads and writes a list
    of at most one. Someone given two roles in the past shows, and keeps, the one that counts."""

    def __init__(self):
        super().__init__(Group.objects.filter(name__in=ROLES), required=False, widget=forms.RadioSelect, blank=True,
                         empty_label="No role (a department contact, or not decided yet)", label="Role")

    def prepare_value(self, value):
        if isinstance(value, list | tuple | models.QuerySet):
            names = {group.name: group.pk for group in value}
            return next((names[role] for role in ROLES if role in names), None)
        return super().prepare_value(value)

    def clean(self, value):
        group = super().clean(value)
        return [group] if group else []

    def label_from_instance(self, group):
        return f"{group.name.removesuffix('s')}: {ROLE_HELP[group.name]}"


class PhaemaUserChangeForm(_AreasMixin, UserChangeForm):
    groups = RoleField()


class PhaemaUserCreationForm(_AreasMixin, UserCreationForm):
    groups = RoleField()


User = get_user_model()
admin.site.unregister(User)


class StaffProfileInline(admin.StackedInline):
    model = StaffProfile
    can_delete = False
    fk_name = "user"
    extra = 1
    verbose_name = verbose_name_plural = "Staff details"
    max_num = 1
    fields = ("job_title", "level", "supervisor", "is_external", "organisation", "access_ends")
    autocomplete_fields = ["supervisor"]

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        if db_field.name == "level":  # the council's own names
            kwargs["choices"] = list(SurveyorLevel.objects.values_list("code", "name"))
        return super().formfield_for_choice_field(db_field, request, **kwargs)


@admin.register(User)
class PhaemaUserAdmin(UserAdmin):
    form = PhaemaUserChangeForm
    add_form = PhaemaUserCreationForm
    inlines = [StaffProfileInline]
    search_fields = ("username", "first_name", "last_name", "email")
    list_display = ("username", "first_name", "last_name", "email", "role", "level", "outside", "supervisor", "two_step",
                    "is_active", "last_login")
    actions = ["reset_two_step"]
    list_select_related = ("staff_profile",)
    list_filter = ("groups", "staff_profile__is_external", "is_active", "is_superuser")
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Personal details", {"fields": ("first_name", "last_name", "email")}),
        ("Role", {"fields": ("groups", "is_active", "is_superuser"),
                  "description": "Administrators can change everything. Surveyors can change the properties "
                                 "they manage. Viewers can only look. Give each person one role. "
                                 "When someone leaves or changes job, use "
                                 "<a href=\"/people/hand-over/\">Hand over work</a> to move their properties, "
                                 "cases and tasks to colleagues."}),
        ("Access areas", {"fields": ("access_areas",)}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("username", "first_name", "last_name", "email",
                                                 "password1", "password2", "groups", "access_areas"),
                "description": "For an outside user (consultant, contractor, tenant's agent), tick "
                               "\"Outside user\" under Staff details below. Their access ends automatically."}),
    )

    @admin.display(description="Supervisor")
    def supervisor(self, obj):
        boss = supervisor_of(obj)
        return (boss.get_full_name() or boss.username) if boss else "–"

    @admin.display(description="Outside user", ordering="staff_profile__access_ends")
    def outside(self, obj):
        from .outside import ends_on, is_external

        end = ends_on(obj)
        if is_external(obj):
            label = "Yes"
            profile = obj.staff_profile
            if profile.organisation:
                label += f" ({profile.organisation})"
            return f"{label}, until {end:%d %b %Y}" if end else label
        return f"Until {end:%d %b %Y}" if end else "–"

    @admin.display(description="Two-step sign-in", boolean=True)
    def two_step(self, obj):
        from . import two_step

        return two_step.has_two_step(obj)

    @admin.action(description="Reset two-step sign-in (lost phone)")
    def reset_two_step(self, request, queryset):
        from django.contrib import messages

        from . import two_step

        done = 0
        for user in queryset:
            if user.is_superuser and not request.user.is_superuser:
                continue  # only superusers manage superuser accounts
            if two_step.has_two_step(user):
                two_step.turn_off(user, by=request.user)
                done += 1
        self.message_user(request, f"Two-step sign-in reset for {done} {'person' if done == 1 else 'people'}. "
                                   "They set it up again at their next sign-in, or from Two-step sign-in.",
                          messages.SUCCESS)

    @admin.display(description="Role")
    def role(self, obj):
        if obj.is_superuser:
            return "Superuser"
        return ", ".join(g.name for g in obj.groups.all()) or "None"

    @admin.display(description="Surveyor level")
    def level(self, obj):
        from .levels import level_of

        return level_of(obj) or "–"

    def _point_out_gaps(self, request, pk):
        """Say so when an account is saved without something the person will need."""
        user = User.objects.get(pk=pk)
        if not user.is_active:
            return
        from django.contrib import messages

        from apps.space import liaison

        role, name = role_of(user), user.get_full_name() or user.username
        if role is None and not liaison.is_contact(user):
            messages.warning(request, f"This account has no role, so {name} can sign in but not see anything. Choose a role "
                                      "below, or name them as a contact on a department.")
        if not user.email:
            messages.warning(request, f"This account has no email address, so PHAEMA cannot send {name} reminders or a "
                                      "link to reset their password.")
        if role in (SURVEYORS, CONTRIBUTORS, VIEWERS) and not user.access_areas.exists():
            messages.warning(request, f"This account has no access area, so {name} can open properties, leases, events, "
                                      "cases and documents, but none of the optional modules.")

    def get_readonly_fields(self, request, obj=None):
        fields = ["last_login", "date_joined"]
        if not request.user.is_superuser:
            fields.append("is_superuser")
        return fields

    def get_fieldsets(self, request, obj=None):
        sets = super().get_fieldsets(request, obj)
        if obj is not None and not self.has_change_permission(request, obj):
            # Read-only view (a superuser seen by an administrator): access areas are a form field, not a model one.
            sets = [s for s in sets if s[0] != "Access areas"]
        return sets

    def has_change_permission(self, request, obj=None):
        # Only superusers may edit superuser accounts.
        if obj is not None and obj.is_superuser and not request.user.is_superuser:
            return False
        return super().has_change_permission(request, obj)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        if "access_areas" in form.cleaned_data:
            form.instance.access_areas.set(form.cleaned_data["access_areas"])
        from .roles import sync_staff_status

        sync_staff_status(form.instance)
        self._point_out_gaps(request, form.instance.pk)
