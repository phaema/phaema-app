# SPDX-License-Identifier: AGPL-3.0-or-later
from django.contrib import admin

from apps.core.admin_roles import ModuleAdminMixin, ProjectFieldMixin

from .models import CarbonTarget, EnergyMeasure, EnergySettings, Factor, FactorSet, Fuel, Meter


@admin.register(EnergySettings)
class EnergySettingsAdmin(ModuleAdminMixin, admin.ModelAdmin):
    def has_add_permission(self, request):
        return super().has_add_permission(request) and not EnergySettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Fuel)
class FuelAdmin(ModuleAdminMixin, admin.ModelAdmin):
    list_display = ("name", "kind", "unit", "kwh_per_unit", "scope", "active")
    list_editable = ("active",)


class FactorInline(admin.TabularInline):
    model = Factor
    extra = 0


@admin.register(FactorSet)
class FactorSetAdmin(ModuleAdminMixin, admin.ModelAdmin):
    list_display = ("year", "source", "published_on")
    inlines = [FactorInline]


@admin.register(Meter)
class MeterAdmin(ModuleAdminMixin, admin.ModelAdmin):
    list_display = ("property", "fuel", "name", "reference", "kind", "paid_by", "removed_on")
    list_filter = ("fuel", "kind", "paid_by")
    search_fields = ("property__reference", "property__name", "reference", "name")
    raw_id_fields = ("property",)


@admin.register(CarbonTarget)
class CarbonTargetAdmin(ModuleAdminMixin, admin.ModelAdmin):
    list_display = ("name", "baseline_year", "target_year", "reduction_pct", "scopes", "active")


@admin.register(EnergyMeasure)
class EnergyMeasureAdmin(ModuleAdminMixin, ProjectFieldMixin, admin.ModelAdmin):
    list_display = ("property", "title", "kind", "status", "installed_on", "expected_kwh")
    list_filter = ("status", "kind")
    search_fields = ("property__reference", "property__name", "title")
    raw_id_fields = ("property", "project", "job")
