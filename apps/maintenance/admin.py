# SPDX-License-Identifier: AGPL-3.0-or-later
from django import forms
from django.contrib import admin

from apps.core.admin_roles import ModuleAdminMixin, ProjectFieldMixin, RoleAdminMixin

from .models import Component, Contract, Contractor, Job, PlannedTask
from .responsibility import covers


@admin.register(Contractor)
class ContractorAdmin(ModuleAdminMixin, RoleAdminMixin, admin.ModelAdmin):
    list_display = ("name", "trades", "approved", "insurance_expires", "active")
    list_filter = ("approved", "active")
    search_fields = ("name", "trades", "company_number")
    fieldsets = (
        (None, {"fields": ("name", "company_number", "trades", "approved", "active")}),
        ("Contact", {"fields": ("contact_name", "email", "phone", "emergency_phone", "address")}),
        ("Insurance and accreditation", {"fields": ("insurer", "public_liability", "insurance_expires",
                                                    "accreditations")}),
        ("Finance", {"fields": ("finance_supplier_ref", "notes")}),
    )

    def view_on_site(self, obj):
        return obj.get_absolute_url()


@admin.register(Contract)
class ContractAdmin(ModuleAdminMixin, RoleAdminMixin, admin.ModelAdmin):
    list_display = ("title", "contractor", "starts", "ends", "annual_value", "retender_due")
    search_fields = ("title", "reference", "contractor__name")
    autocomplete_fields = ("contractor", "properties")


@admin.register(Component)
class ComponentAdmin(ModuleAdminMixin, RoleAdminMixin, admin.ModelAdmin):
    belongs_to = "property"
    list_display = ("name", "property", "category", "condition", "replace_year", "replacement_cost")
    list_filter = ("category", "condition", "capital")
    search_fields = ("name", "property__reference", "property__name", "uniclass")
    autocomplete_fields = ("property",)
    fieldsets = (
        (None, {"fields": ("property", "name", "category", "location")}),
        ("Classification", {"fields": ("uniclass", "nrm3", "quantity", "unit")}),
        ("Life and condition", {"fields": ("installed_year", "life_years", "condition", "condition_on",
                                           "replacement_cost", "capital")}),
        ("Notes", {"fields": ("notes",)}),
    )

    def view_on_site(self, obj):
        return obj.get_absolute_url()


@admin.register(PlannedTask)
class PlannedTaskAdmin(ModuleAdminMixin, RoleAdminMixin, admin.ModelAdmin):
    belongs_to = "property"
    list_display = ("title", "property", "frequency_months", "statutory", "next_due", "contractor", "active")
    list_filter = ("statutory", "category", "active")
    search_fields = ("title", "property__reference", "property__name")
    autocomplete_fields = ("property", "component", "contractor", "contract")

    def view_on_site(self, obj):
        return obj.get_absolute_url()


class JobForm(forms.ModelForm):
    def clean(self):
        data = super().clean()
        lease, prop = data.get("lease"), data.get("property")
        if lease and prop and {"lease", "property"} & set(self.changed_data) and not covers(lease, prop):
            self.add_error("lease", "This agreement does not cover the job's property. A repair can be charged only to "
                                    "a tenant of the property, the building it is in, or part of it.")
        return data


@admin.register(Job)
class JobAdmin(ModuleAdminMixin, ProjectFieldMixin, RoleAdminMixin, admin.ModelAdmin):
    form = JobForm
    list_display = ("__str__", "property", "priority", "status", "contractor", "target_date")
    list_filter = ("status", "priority", "responsibility")
    search_fields = ("title", "number", "property__reference", "contractor__name")
    autocomplete_fields = ("property", "component", "planned_task", "lease", "case", "contractor")
    # Ordering, completing and approving are done on the job's own page, which applies the approval limit.
    readonly_fields = ("status", "ordered_on", "completed_on", "actual_cost", "contractor_response",
                       "contractor_response_at", "approval_status", "approver", "approval_requested_by",
                       "approved_amount", "approved_by", "approved_at", "approval_comments")

    def get_readonly_fields(self, request, obj=None):
        return self.readonly_fields if obj is None else ("estimate", *self.readonly_fields)

    def save_model(self, request, obj, form, change):
        if change and "contractor" in form.changed_data and form.initial.get("contractor"):
            from .workflow import contractor_changed

            contractor_changed(obj)
        super().save_model(request, obj, form, change)

    def view_on_site(self, obj):
        return obj.get_absolute_url()
