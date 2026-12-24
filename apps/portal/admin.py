# SPDX-License-Identifier: AGPL-3.0-or-later
"""Edit records: tenant portal accounts (added by estates, never by tenants) and contact changes tenants ask for."""
from django import forms
from django.contrib import admin, messages

from apps.core.levels import can_change_agreement, may
from apps.core.roles import is_administrator, is_surveyor

from . import access, emails
from .models import ContactChange, PortalAccount


class _EstatesOnly:
    """Administrators and surveyors: the people who deal with tenants."""

    def _ok(self, request):
        return is_administrator(request.user) or is_surveyor(request.user)

    def has_module_permission(self, request):
        return self._ok(request)

    def has_view_permission(self, request, obj=None):
        return self._ok(request)

    def has_change_permission(self, request, obj=None):
        return self._ok(request)


class PortalAccountForm(forms.ModelForm):
    """Surveyors add accounts for tenants of properties they manage, and give sight of the finances or facilities only
    when they can see the same themselves."""

    user = None  # set for each request by get_form

    def clean(self):
        data = super().clean()
        party = data.get("party", self.instance.party if self.instance.party_id else None)
        if party is None:
            return data
        if not access.manages_tenant(self.user, party):
            self.add_error("party" if "party" in self.fields else None,
                           "You can only give accounts to tenants of properties you manage.")
            return data
        if data.get("facilities") and not access.sees_facilities(self.user, party):
            self.add_error("facilities", "You cannot open every module this shows (service charges, compliance and "
                                         "repairs). Untick Facilities, or ask an administrator.")
        if data.get("finance") and not access.sees_finance(self.user, party):
            self.add_error("finance", "You cannot see this tenant's rent account, so you cannot give sight of it. "
                                      "Untick Finance, or ask an administrator.")
        return data


@admin.register(PortalAccount)
class PortalAccountAdmin(_EstatesOnly, admin.ModelAdmin):
    form = PortalAccountForm
    list_display = ["name", "email", "party", "finance", "facilities", "active", "invited_at", "last_sign_in"]
    list_filter = ["active", "finance", "facilities"]
    search_fields = ["name", "email", "party__name"]
    autocomplete_fields = ["party"]
    fields = ["party", "name", "email", "finance", "facilities", "active", "invited_by", "invited_at",
              "last_sign_in"]
    readonly_fields = ["invited_by", "invited_at", "last_sign_in"]
    actions = ["send_invitations"]

    def has_add_permission(self, request):
        return self._ok(request) and may(request.user, "can_share_with_tenants")

    def has_change_permission(self, request, obj=None):
        return self._ok(request) and (obj is None or access.manages_tenant(request.user, obj.party))

    def get_readonly_fields(self, request, obj=None):
        # An account that sees the finances or facilities: someone who cannot see them may stop it, but not point it
        # elsewhere.
        if not may(request.user, "can_share_with_tenants"):  # they can stop an account, not start or change one
            return [f for f in self.fields if f != "active" or obj is None or not obj.active]
        locked = []
        if obj is not None and obj.finance and not access.sees_finance(request.user, obj.party):
            locked.append("finance")
        if obj is not None and obj.facilities and not access.sees_facilities(request.user, obj.party):
            locked.append("facilities")
        return [*self.readonly_fields, *(["party", "email", *locked] if locked else [])]

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        return type("PortalAccountRequestForm", (form,), {"user": request.user})

    def get_changeform_initial_data(self, request):
        from apps.core.access import scope

        return {"finance": is_administrator(request.user) or scope(request.user, "ledger") is not None,
                **super().get_changeform_initial_data(request)}

    def has_delete_permission(self, request, obj=None):
        return False  # untick "active" instead, so the change log keeps who had access

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change:
            emails.invite(obj, request.user)
            messages.info(request, f"Invitation sent to {obj.email}.")

    @admin.action(description="Send the invitation email again")
    def send_invitations(self, request, queryset):
        n = 0
        for account in queryset.filter(active=True).select_related("party"):
            if not access.manages_tenant(request.user, account.party) or not may(request.user, "can_share_with_tenants"):
                continue
            emails.invite(account, request.user)
            n += 1
        self.message_user(request, f"{n} invitation(s) sent.")


@admin.register(ContactChange)
class ContactChangeAdmin(_EstatesOnly, admin.ModelAdmin):
    """Anyone in estates can see these. Accepting one changes where demands go, so it follows the rule for editing the
    agreement: its managing surveyor or an administrator."""

    list_display = ["created_at", "lease", "account", "status", "decided_by"]
    list_filter = ["status"]
    search_fields = ["lease__reference", "account__email"]
    actions = ["accept", "decline"]

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def _mine(self, request, queryset):
        waiting = list(queryset.filter(status=ContactChange.Status.WAITING).select_related("lease"))
        mine = [c for c in waiting if can_change_agreement(request.user, c.lease)]
        if len(mine) < len(waiting):
            self.message_user(request, f"{len(waiting) - len(mine)} left alone: only an administrator, or the "
                                       "managing surveyor if their level lets them change agreements, can decide them.", messages.WARNING)
        return mine

    @admin.action(description="Accept the selected changes (updates the agreement's contact for demands)")
    def accept(self, request, queryset):
        n = 0
        for change in self._mine(request, queryset):
            change.accept(request.user)
            n += 1
        self.message_user(request, f"{n} change(s) accepted.")

    @admin.action(description="Decline the selected changes")
    def decline(self, request, queryset):
        n = 0
        for change in self._mine(request, queryset):
            change.decline(request.user)
            n += 1
        self.message_user(request, f"{n} change(s) declined.")
