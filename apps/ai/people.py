# SPDX-License-Identifier: AGPL-3.0-or-later
"""Who may use the AI assistant. Checked when a person signs in to it and again on every request, so a person who
leaves, loses the permission or passes their access end date stops at once, whatever tokens their AI app holds."""
from django.conf import settings


def enabled():
    """Switched on by the installer (PHAEMA_AI_ASSISTANT) and by an administrator (Module settings)."""
    from apps.core.models import ModuleSettings

    return bool(settings.PHAEMA_AI_ASSISTANT) and ModuleSettings.load().ai_assistant_enabled


def refusal(user):
    """Why this person may not use the AI assistant, or "" when they may."""
    from apps.core.access import can_use
    from apps.core.levels import can_download
    from apps.core.outside import access_ended, is_external
    from apps.core.roles import role_of

    if user is None or not user.is_active:
        return "This PHAEMA account is closed."
    if access_ended(user):
        return "This person's access to PHAEMA has ended."
    if is_external(user):
        return "The AI assistant is for council staff only."
    if role_of(user) is None:
        return "This person has no role in PHAEMA."
    if not can_use(user, "assistant"):
        return ("This person has not been given the AI assistant. An administrator can give it with an access "
                "area, or to a whole role in Module settings.")
    if not can_download(user):  # it hands lists of records to another program, as the API does
        return "This person's level does not let them take records out of PHAEMA, which includes the AI assistant."
    return ""
