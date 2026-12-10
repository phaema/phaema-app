# SPDX-License-Identifier: AGPL-3.0-or-later
from django import forms
from django.contrib import admin, messages
from django.utils import timezone

from . import oauth
from .models import AiApp, Connection, ToolCall


class AdministratorsOnly:
    def _admin(self, request):
        from apps.core.roles import is_administrator

        return is_administrator(request.user)

    def has_module_permission(self, request):
        return self._admin(request)

    def has_view_permission(self, request, obj=None):
        return self._admin(request)


@admin.register(ToolCall)
class ToolCallAdmin(AdministratorsOnly, admin.ModelAdmin):
    """Administrators only, read only: the record of what the AI assistant asked PHAEMA for."""

    list_display = ("at", "user", "via", "tool", "outcome", "rows", "truncated", "personal_data", "duration_ms")
    list_filter = ("outcome", "via", "tool")
    search_fields = ("user__username", "tool")
    date_hierarchy = "at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class AiAppForm(forms.ModelForm):
    redirect_uris = forms.CharField(
        label="Return addresses", widget=forms.Textarea(attrs={"rows": 3, "cols": 80}),
        help_text=AiApp._meta.get_field("redirect_uris").help_text)
    with_secret = forms.BooleanField(
        label="Give it a client secret", required=False, initial=True,
        help_text="For apps that run on a server and can keep a secret, such as a Copilot Studio agent. Leave "
                  "unticked for a program on a person's own computer (Claude Desktop, the MCP Inspector), which "
                  "uses PKCE only.")

    class Meta:
        model = AiApp
        fields = ["name", "redirect_uris", "blocked"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["redirect_uris"] = "\n".join(self.instance.redirect_uris or [])
            del self.fields["with_secret"]

    def clean_redirect_uris(self):
        uris = [line.strip() for line in self.cleaned_data["redirect_uris"].splitlines() if line.strip()]
        if not 1 <= len(uris) <= 5:
            raise forms.ValidationError("Give one to five return addresses.")
        wrong = [u for u in uris if not oauth.redirect_uri_allowed(u)]
        if wrong:
            raise forms.ValidationError("Each must start with https://, or http://localhost for a program on the "
                                        "person's own computer: " + ", ".join(wrong))
        return uris


@admin.register(AiApp)
class AiAppAdmin(AdministratorsOnly, admin.ModelAdmin):
    """AI programs allowed to ask people to sign in to the AI assistant. A client secret is shown once."""

    form = AiAppForm
    list_display = ("name", "client_id", "added", "added_at", "secret_shown", "blocked")
    list_filter = ("added", "blocked")
    search_fields = ("name", "client_id")
    readonly_fields = ("client_id", "added", "added_at", "added_by", "added_from", "secret_shown")
    actions = ["block_apps"]

    def has_add_permission(self, request):
        return self._admin(request)

    def has_change_permission(self, request, obj=None):
        return self._admin(request)

    def has_delete_permission(self, request, obj=None):
        return False  # block instead, so the log can be traced back

    @admin.display(description="Client secret")
    def secret_shown(self, obj):
        return "Yes (shown once when added)" if obj.confidential else "No (PKCE only)"

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        context.update(show_save_and_add_another=False, show_save_and_continue=False)
        return super().render_change_form(request, context, add, change, form_url, obj)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.new_client_id()
            obj.added_by = request.user
            if form.cleaned_data.get("with_secret"):
                request._phaema_client_secret = obj.new_secret()
        super().save_model(request, obj, form, change)
        if obj.blocked:
            for connection in obj.connections.filter(revoked_at__isnull=True):
                connection.end(by=request.user, reason="app blocked")

    def response_add(self, request, obj, post_url_continue=None):
        from django.template.response import TemplateResponse

        context = {**self.admin_site.each_context(request), "app": obj, "title": "AI assistant app added",
                   "secret": getattr(request, "_phaema_client_secret", None), "opts": self.model._meta,
                   "endpoints": oauth.authorization_server_metadata(), "resource": oauth.resource()}
        response = TemplateResponse(request, "admin/ai/aiapp/added.html", context)
        response["Cache-Control"] = "no-store"
        return response

    @admin.action(description="Block the selected apps (and end their sign-ins)")
    def block_apps(self, request, queryset):
        for app in queryset:
            app.blocked = True
            app.save(update_fields=["blocked"])
            for connection in app.connections.filter(revoked_at__isnull=True):
                connection.end(by=request.user, reason="app blocked")
        messages.success(request, "Blocked.")


@admin.register(Connection)
class ConnectionAdmin(AdministratorsOnly, admin.ModelAdmin):
    """Who is signed in to the AI assistant through which app. Administrators can end any of them."""

    list_display = ("user", "app", "started_at", "last_used_at", "ends_at", "state")
    list_filter = ("app",)
    search_fields = ("user__username", "app__name")
    fields = ("user", "app", "scope", "started_at", "last_used_at", "last_used_from", "ends_at", "state",
              "revoked_at", "revoked_by", "revoked_reason")
    readonly_fields = fields
    actions = ["end_connections"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="State")
    def state(self, obj):
        if obj.revoked_at:
            return f"Ended {obj.revoked_at:%d %b %Y %H:%M}"
        return "Signed in" if obj.is_live() else "Ended"

    @admin.action(description="End the selected sign-ins now")
    def end_connections(self, request, queryset):
        count = 0
        for connection in queryset.filter(revoked_at__isnull=True, ends_at__gt=timezone.now()):
            connection.end(by=request.user, reason="ended by an administrator")
            count += 1
        messages.success(request, f"{count} ended.")
