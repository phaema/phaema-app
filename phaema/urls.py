# SPDX-License-Identifier: AGPL-3.0-or-later
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from apps.ai import oauth_views as ai_oauth
from apps.ai import views as ai_views
from apps.connectors import views as connector_views
from apps.core import (
    account_requests,
    administration,
    cover_views,
    find,
    handover_views,
    password_reset,
    team_work,
    two_step_views,
)
from apps.core import views as core_views
from apps.leases import event_views
from apps.leases.api import LeaseViewSet, PartyViewSet
from apps.properties import ogc, opendata
from apps.properties.api import PropertyViewSet, TitleViewSet

router = DefaultRouter()
router.register("properties", PropertyViewSet)
router.register("titles", TitleViewSet)
router.register("leases", LeaseViewSet)
router.register("parties", PartyViewSet)

handler403 = "apps.core.error_pages.refused"
handler404 = "apps.core.error_pages.not_found"

urlpatterns = [
    path("", core_views.dashboard, name="dashboard"),
    path("login/", two_step_views.PhaemaLoginView.as_view(), name="login"),
    path("login/code/", two_step_views.login_code, name="login-code"),
    path("login/sso/", connector_views.sso_login, name="sso-login"),
    path("login/sso/callback/", connector_views.sso_callback, name="sso-callback"),
    path("settings/microsoft-365/", connector_views.microsoft_365, name="microsoft-365"),
    path("account/two-step/", two_step_views.security, name="two-step"),
    path("account/set-password/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="registration/set_password.html", success_url="/account/set-password/done/",
        post_reset_login=False), name="set-password"),
    path("account/set-password/done/", auth_views.PasswordResetCompleteView.as_view(
        template_name="registration/set_password_done.html"), name="set-password-done"),
    path("account/forgot-password/", password_reset.forgot_password, name="forgot-password"),
    path("account/reset-password/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="registration/set_password.html", success_url="/account/set-password/done/?reset=1",
        post_reset_login=False, token_generator=password_reset.reset_tokens), name="reset-password"),
    path("account/password/", auth_views.PasswordChangeView.as_view(
        template_name="registration/change_password.html", success_url="/account/password/done/"),
        name="change-password"),
    path("account/password/done/", auth_views.PasswordChangeDoneView.as_view(
        template_name="registration/change_password_done.html"), name="change-password-done"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("health/", core_views.health, name="health"),
    path("mcp", ai_views.endpoint, name="mcp"),
    # Signing in to the AI assistant (OAuth 2.1). All answer 404 while the assistant is off.
    path(".well-known/oauth-protected-resource", ai_oauth.protected_resource),
    path(".well-known/oauth-protected-resource/mcp", ai_oauth.protected_resource, name="ai-resource-metadata"),
    path(".well-known/oauth-authorization-server", ai_oauth.authorization_server, name="ai-server-metadata"),
    path("oauth/authorize", ai_oauth.authorize, name="ai-authorize"),
    path("oauth/token", ai_oauth.token, name="ai-token"),
    path("oauth/register", ai_oauth.register, name="ai-register"),
    path("oauth/revoke", ai_oauth.revoke, name="ai-revoke"),
    path("account/ai-assistant/", ai_oauth.my_connections, name="ai-connections"),
    path("health/full/", core_views.health_full, name="health-full"),
    path("request-account/", account_requests.request_account, name="request-account"),
    path("changes/", core_views.change_list, name="changes"),
    path("search/", find.find, name="find"),
    path("administration/", administration.administration, name="administration"),
    path("people/hand-over/", handover_views.hand_over, name="hand-over"),
    path("people/give-work/", team_work.give_work, name="give-work"),
    path("people/cover/", cover_views.cover, name="cover"),
    path("changes/<int:pk>/", core_views.change_detail, name="change"),
    path("text-size/<str:size>/", core_views.set_text_size, name="text-size"),
    path("theme/<str:theme>/", core_views.set_theme, name="theme"),
    path("language/<str:code>/", core_views.set_language, name="language"),
    path("style/<str:skin>/", core_views.set_skin, name="skin"),
    path("files/<path:path>", core_views.protected_file, name="file"),
    path("properties/", include("apps.properties.urls")),
    path("leases/", include("apps.leases.urls")),
    path("reports/", include("apps.reports.urls")),
    path("import/", include("apps.imports.urls")),
    path("help/", include("apps.help.urls")),
    path("rents/", include("apps.ledger.urls")),
    path("service-charges/", include("apps.servicecharges.urls")),
    path("maintenance/", include("apps.maintenance.urls")),
    path("compliance/", include("apps.compliance.urls")),
    path("valuations/", include("apps.valuations.urls")),
    path("space/", include("apps.space.urls")),
    path("energy/", include("apps.energy.urls")),
    path("occupier/", include("apps.space.liaison_urls")),
    path("tenant/", include("apps.portal.urls")),
    path("contractor/", include("apps.maintenance.contractor_urls")),
    path("strategy/", include("apps.strategy.urls")),
    path("documents/", include("apps.documents.urls")),
    path("open-data/", opendata.index, name="open-data"),
    path("open-data/<slug:slug>.<str:fmt>", opendata.dataset, name="open-data-file"),
    path("cases/", include("apps.cases.urls")),
    path("projects/", include("apps.projects.urls")),
    path("calendar/<str:token>.ics", event_views.calendar_feed, name="calendar-feed"),
    path("admin/login/", two_step_views.admin_login_redirect),
    path("admin/", admin.site.urls),
    path("api/ogc/", ogc.LandingPage.as_view(), name="ogc-landing"),
    path("api/ogc/conformance", ogc.Conformance.as_view(), name="ogc-conformance"),
    path("api/ogc/collections", ogc.Collections.as_view(), name="ogc-collections"),
    path("api/ogc/collections/<slug:cid>", ogc.Collection.as_view(), name="ogc-collection"),
    path("api/ogc/collections/<slug:cid>/items", ogc.Items.as_view(), name="ogc-items"),
    path("api/ogc/collections/<slug:cid>/items/<str:reference>", ogc.Items.as_view(), name="ogc-item"),
    path("api/", include(router.urls)),
    path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
]
