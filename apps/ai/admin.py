# SPDX-License-Identifier: AGPL-3.0-or-later
from django.contrib import admin

from .models import ToolCall


@admin.register(ToolCall)
class ToolCallAdmin(admin.ModelAdmin):
    """Administrators only, read only: the record of what the AI assistant asked PHAEMA for."""

    list_display = ("at", "user", "tool", "outcome", "rows", "truncated", "personal_data", "duration_ms")
    list_filter = ("outcome", "tool")
    search_fields = ("user__username", "tool")
    date_hierarchy = "at"

    def _admin(self, request):
        from apps.core.roles import is_administrator

        return is_administrator(request.user)

    def has_module_permission(self, request):
        return self._admin(request)

    def has_view_permission(self, request, obj=None):
        return self._admin(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
