# SPDX-License-Identifier: AGPL-3.0-or-later
"""A record of every request the AI assistant makes to PHAEMA: who it acted for, which tool, what it asked for and
how much came back. Kept for a year, then removed by the daily housekeeping."""
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class ToolCall(models.Model):
    class Outcome(models.TextChoices):
        OK = "ok", _("Answered")
        REFUSED = "refused", _("Refused (no access)")
        NOT_FOUND = "not_found", _("Not found")
        LIMITED = "limited", _("Refused (too many requests)")
        ERROR = "error", _("Error")

    at = models.DateTimeField(_("when"), auto_now_add=True, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+",
                             verbose_name=_("acted for"))
    token = models.ForeignKey("core.ApiToken", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                              verbose_name=_("API token"))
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
