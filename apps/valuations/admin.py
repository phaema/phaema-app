# SPDX-License-Identifier: AGPL-3.0-or-later
from django.contrib import admin

from apps.core.admin_roles import ModuleAdminMixin, ProjectFieldMixin

from .models import (
    AssetClass,
    AuditReview,
    Classification,
    IndexPoint,
    ReinstatementCost,
    Valuation,
    ValuationSettings,
    Valuer,
)


@admin.register(AssetClass)
class AssetClassAdmin(ModuleAdminMixin, admin.ModelAdmin):
    list_display = ("name", "basis", "alternative_basis", "cycle_years", "depreciated", "active")


@admin.register(ValuationSettings)
class ValuationSettingsAdmin(ModuleAdminMixin, admin.ModelAdmin):
    def has_add_permission(self, request):
        return super().has_add_permission(request) and not ValuationSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Valuer)
class ValuerAdmin(ModuleAdminMixin, admin.ModelAdmin):
    list_display = ("name", "firm", "status", "user", "rics_number", "registered_valuer", "first_instructed",
                    "active")
    list_filter = ("status", "active")


@admin.register(Classification)
class ClassificationAdmin(ModuleAdminMixin, admin.ModelAdmin):
    list_display = ("property", "asset_class", "effective_from", "reason")
    list_filter = ("asset_class",)
    autocomplete_fields = ("property",)


@admin.register(Valuation)
class ValuationAdmin(ModuleAdminMixin, ProjectFieldMixin, admin.ModelAdmin):
    list_display = ("__str__", "asset_class", "valuer", "value", "status")
    list_filter = ("status", "asset_class")
    search_fields = ("property__reference", "property__name")
    raw_id_fields = ("property", "case")

    def view_on_site(self, obj):
        return obj.get_absolute_url()


@admin.register(AuditReview)
class AuditReviewAdmin(ModuleAdminMixin, admin.ModelAdmin):
    list_display = ("__str__", "reason", "status", "due_on", "assigned_to", "outcome")
    list_filter = ("status", "accounts_year", "reason")
    raw_id_fields = ("valuation",)

    def view_on_site(self, obj):
        return obj.get_absolute_url()


@admin.register(IndexPoint)
class IndexPointAdmin(ModuleAdminMixin, admin.ModelAdmin):
    list_display = ("index", "on", "value", "source")
    list_filter = ("index",)


@admin.register(ReinstatementCost)
class ReinstatementCostAdmin(ModuleAdminMixin, admin.ModelAdmin):
    list_display = ("property", "assessed_on", "amount", "method", "valuer", "assessed_by", "next_full_assessment")
    list_filter = ("method",)
    search_fields = ("property__reference", "property__name")
    raw_id_fields = ("property",)
