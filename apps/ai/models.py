# SPDX-License-Identifier: AGPL-3.0-or-later
"""The AI assistant's records.

ToolCall: every request the AI makes to PHAEMA: who it acted for, how it signed in, which tool, what it asked for and
how much came back. Kept for a year, then removed by the daily housekeeping.

Sign-in per person (OAuth 2.1, stage 2): AiApp is an AI program allowed to ask people to sign in (added by an
administrator, or registered by itself when the council allows it); SignInCode is the one-time code given to it
after the person agrees; Connection is one person's sign-in for one app, holding the hashes of its tokens. Only
hashes of codes, tokens and secrets are kept.
"""
import hashlib
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class AiApp(models.Model):
    """An AI program that people may connect to PHAEMA, such as a Copilot Studio agent or Claude Desktop."""

    class Added(models.TextChoices):
        ADMINISTRATOR = "admin", _("By an administrator")
        ITSELF = "self", _("Registered itself")

    name = models.CharField(_("name"), max_length=80,
                            help_text=_("Shown to people when they are asked to agree, such as \"Copilot: PHAEMA "
                                        "agent\"."))
    client_id = models.CharField(_("client ID"), max_length=64, unique=True, editable=False)
    redirect_uris = models.JSONField(
        _("return addresses"), default=list,
        help_text=_("Where the person is sent back after agreeing, one per line, exactly as the app sends it. "
                    "Must start with https://, or http://localhost for a program on the person's own computer. "
                    "For Copilot Studio, copy the redirect URL it shows."))
    secret_hash = models.CharField(max_length=64, blank=True, editable=False)
    added = models.CharField(_("added"), max_length=5, choices=Added.choices, default=Added.ADMINISTRATOR,
                             editable=False)
    added_at = models.DateTimeField(_("added on"), auto_now_add=True)
    added_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
                                 on_delete=models.SET_NULL, related_name="+", verbose_name=_("added by"))
    added_from = models.CharField(_("registered from"), max_length=45, blank=True, editable=False)
    blocked = models.BooleanField(_("blocked"), default=False,
                                  help_text=_("A blocked app cannot sign anyone in, and its connections stop working."))

    class Meta:
        ordering = ["name"]
        verbose_name = _("AI assistant app")
        verbose_name_plural = _("AI assistant apps")

    def __str__(self):
        return self.name

    @property
    def confidential(self):
        return bool(self.secret_hash)

    def new_client_id(self):
        self.client_id = "phaema-app-" + secrets.token_urlsafe(16)

    def new_secret(self):
        """Make a client secret, keep its hash and return it (shown once)."""
        secret = "phaema_cs_" + secrets.token_urlsafe(32)
        self.secret_hash = digest(secret)
        return secret

    def secret_matches(self, secret):
        return bool(self.secret_hash and secret) and secrets.compare_digest(self.secret_hash, digest(secret))


class SignInCode(models.Model):
    """The one-time code an app swaps for tokens, valid for a few minutes, with the PKCE challenge it must answer."""

    code_hash = models.CharField(max_length=64, unique=True)
    app = models.ForeignKey(AiApp, on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    redirect_uri = models.CharField(max_length=2000)
    challenge = models.CharField(max_length=128)
    scope = models.CharField(max_length=200)
    resource = models.CharField(max_length=2000)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    connection = models.ForeignKey("Connection", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")


class Connection(models.Model):
    """One person signed in to the AI assistant through one app: what they agreed to, and until when."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ai_connections",
                             verbose_name=_("person"))
    app = models.ForeignKey(AiApp, on_delete=models.CASCADE, related_name="connections", verbose_name=_("app"))
    scope = models.CharField(_("may"), max_length=200)
    resource = models.CharField(max_length=2000)
    access_hash = models.CharField(max_length=64, unique=True)
    access_expires = models.DateTimeField()
    refresh_hash = models.CharField(max_length=64, unique=True, null=True, blank=True)
    previous_refresh_hash = models.CharField(max_length=64, blank=True, db_index=True)
    started_at = models.DateTimeField(_("signed in"), auto_now_add=True)
    ends_at = models.DateTimeField(_("ends"))
    last_used_at = models.DateTimeField(_("last used"), null=True, blank=True)
    last_used_from = models.CharField(_("last used from"), max_length=45, blank=True)
    revoked_at = models.DateTimeField(_("ended early"), null=True, blank=True)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", verbose_name=_("ended by"))
    revoked_reason = models.CharField(_("why it was ended"), max_length=120, blank=True)

    class Meta:
        ordering = ["-started_at"]
        verbose_name = _("AI assistant connection")
        verbose_name_plural = _("AI assistant connections")

    def __str__(self):
        return f"{self.app} for {self.user}"

    def is_live(self, now=None):
        now = now or timezone.now()
        return self.revoked_at is None and self.ends_at > now and not self.app.blocked

    def end(self, by=None, reason=""):
        if self.revoked_at is None:
            self.revoked_at, self.revoked_by, self.revoked_reason = timezone.now(), by, reason[:120]
            self.save(update_fields=["revoked_at", "revoked_by", "revoked_reason"])


class ToolCall(models.Model):
    class Outcome(models.TextChoices):
        OK = "ok", _("Answered")
        REFUSED = "refused", _("Refused (no access)")
        NOT_FOUND = "not_found", _("Not found")
        LIMITED = "limited", _("Refused (too many requests)")
        ERROR = "error", _("Error")

    class Via(models.TextChoices):
        PHAEMA = "phaema", _("PHAEMA sign-in")
        ENTRA = "entra", _("Microsoft Entra ID")
        API_TOKEN = "token", _("API token (testing)")

    at = models.DateTimeField(_("when"), auto_now_add=True, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+",
                             verbose_name=_("acted for"))
    via = models.CharField(_("signed in with"), max_length=10, choices=Via.choices, blank=True)
    token = models.ForeignKey("core.ApiToken", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                              verbose_name=_("API token"))
    connection = models.ForeignKey(Connection, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                                   verbose_name=_("connection"))
    tool = models.CharField(_("tool"), max_length=60)
    arguments = models.JSONField(_("asked for"), default=dict, blank=True)
    outcome = models.CharField(_("outcome"), max_length=10, choices=Outcome.choices)
    rows = models.PositiveIntegerField(_("records returned"), default=0)
    truncated = models.BooleanField(_("cut short at the row limit"), default=False)
    personal_data = models.CharField(_("personal data setting"), max_length=10, blank=True)
    duration_ms = models.PositiveIntegerField(_("time taken (ms)"), default=0)

    class Meta:
        ordering = ["-at"]
        verbose_name = _("AI assistant request")
        verbose_name_plural = _("AI assistant requests")

    def __str__(self):
        return f"{self.tool} for {self.user} at {self.at:%d %b %Y %H:%M}"
