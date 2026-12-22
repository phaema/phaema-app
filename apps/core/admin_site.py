# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Django admin as PHAEMA uses it: 'Edit records', and the lists opened from the Administration page."""
from django.contrib import admin
from django.contrib.admin.apps import AdminConfig
from django.utils.translation import gettext_lazy as _


class PhaemaAdminConfig(AdminConfig):
    default_site = "apps.core.admin_site.PhaemaAdminSite"


class PhaemaAdminSite(admin.AdminSite):
    site_header = "PHAEMA"
    site_title = "PHAEMA"
    site_url = None  # the PHAEMA menu is on every page (templates/admin/base_site.html)
    index_title = _("Edit records")
    index_template = "admin/edit_records.html"

    def everything(self, request):
        """Every list this person can open."""
        return super().get_app_list(request)

    def get_app_list(self, request, app_label=None):
        app_list = super().get_app_list(request, app_label)
        if app_label:
            return app_list
        from .administration import arrange

        return arrange(request, app_list)

    def each_context(self, request):
        from .administration import on_administration_page
        from .roles import is_administrator

        return {**super().each_context(request),
                "from_administration": is_administrator(request.user) and on_administration_page(request)}
