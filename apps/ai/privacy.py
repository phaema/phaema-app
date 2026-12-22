# SPDX-License-Identifier: AGPL-3.0-or-later
"""What personal data the AI assistant may pass on (PHAEMA_AI_PERSONAL_DATA).

withheld (the default)
    The names of tenants and other parties who may be individuals (sole traders, partnerships and "other") are
    replaced by a reference such as P-412, so the AI never sees them; PHAEMA's links show the real names to the
    person asking. Companies, LLPs, charities and public bodies keep their names, which are not personal data.
    Free text (case titles, task descriptions, titles staff give lease events, notes, outcomes, descriptions of
    remedial actions) is left out, because it can contain names.
full
    What the person could see on screen, including free text. For use once the council's DPIA covers the AI
    platform it has chosen.

In both settings, contact names, email addresses, phone numbers and bank details are never returned, nor are the
contents of documents. Council staff are named (managing surveyor, case owner), as on every screen: they act for the
council, not as private individuals.
"""
from django.conf import settings

WITHHELD = "withheld"
FULL = "full"
NAMED_TYPES = {"company", "llp", "charity", "public"}
TEXT_LIMIT = 1000


def mode():
    value = str(getattr(settings, "PHAEMA_AI_PERSONAL_DATA", WITHHELD)).strip().lower()
    return FULL if value == FULL else WITHHELD


def full():
    return mode() == FULL


def party(p):
    """A tenant, landlord or other party: a reference, its type and, where allowed, its name."""
    if p is None:
        return None
    shown = full() or p.party_type in NAMED_TYPES
    return {"ref": f"P-{p.pk}", "name": p.name if shown else None, "type": p.get_party_type_display(),
            "name_withheld": not shown}


def text(value):
    """Free text from a record, or None when it is withheld."""
    if not full() or not value:
        return None
    value = str(value)
    return value if len(value) <= TEXT_LIMIT else value[:TEXT_LIMIT] + "…"


def staff(user):
    if user is None:
        return None
    return user.get_full_name() or user.get_username()
