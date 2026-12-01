# SPDX-License-Identifier: AGPL-3.0-or-later
"""Settings that must be right before PHAEMA serves real people.

These run with every management command, including the 'migrate' that starts the web container, so an error
stops a live site from starting with a development setting. They only apply with DEBUG off; the stricter ones only
on a public site (a PHAEMA_BASE_URL starting https://). The SECRET_KEY rule is in settings.py itself.
"""
from django.conf import settings
from django.core.checks import Error, Warning, register

DEV_DB_PASSWORDS = {"", "phaema", "phaema-local", "postgres", "password", "change-me"}


def _public():
    return str(getattr(settings, "PHAEMA_BASE_URL", "")).startswith("https://")


@register()
def live_settings(app_configs, **kwargs):
    if settings.DEBUG:
        return []
    found = []
    public = _public()
    password = settings.DATABASES["default"].get("PASSWORD") or ""
    if public and (password in DEV_DB_PASSWORDS or len(password) < 16):
        found.append(Error(
            "The database password is missing, short or a published example.",
            hint="Set DB_PASSWORD in .env to a long random value (deploy/install-server.sh does this) and give the "
                 "database user 'phaema' the same password (ALTER USER phaema PASSWORD '...').",
            id="phaema.E001"))
    if public and not (settings.SESSION_COOKIE_SECURE and settings.CSRF_COOKIE_SECURE):
        found.append(Error(
            "Sign-in cookies would be sent over plain HTTP on a public site.",
            hint="Set SECURE_COOKIES=True in .env.", id="phaema.E002"))
    if settings.PHAEMA_PORTAL_SHOW_CODES and not settings.PHAEMA_DEMO_SITE:
        found.append(Error(
            "PHAEMA_PORTAL_SHOW_CODES shows tenant portal sign-in codes on screen, which is for test sites only.",
            hint="Remove PHAEMA_PORTAL_SHOW_CODES from .env, or set PHAEMA_DEMO_SITE=True on a test site.",
            id="phaema.E003"))
    if "*" in settings.ALLOWED_HOSTS:
        found.append(Warning(
            "ALLOWED_HOSTS accepts any address.",
            hint="List only PHAEMA's own address in ALLOWED_HOSTS.", id="phaema.W001"))
    if public and not (settings.PHAEMA_BEHIND_HTTPS_PROXY or settings.SECURE_SSL_REDIRECT):
        found.append(Warning(
            "PHAEMA_BASE_URL is https but PHAEMA does not know it is behind an HTTPS proxy.",
            hint="Set BEHIND_HTTPS_PROXY=True when a proxy (such as the installer's Caddy) ends HTTPS.",
            id="phaema.W002"))
    if public and not getattr(settings, "EMAIL_HOST", "") and not settings.PHAEMA_M365_CLIENT_ID:
        found.append(Warning(
            "No email is set up, so reminders, password resets and alerts are only written to the log.",
            hint="Set EMAIL_HOST and its settings in .env, or connect Microsoft 365.", id="phaema.W003"))
    return found
