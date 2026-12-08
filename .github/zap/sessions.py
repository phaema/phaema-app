# SPDX-License-Identifier: AGPL-3.0-or-later
"""Signed-in sessions for the ZAP scan (.github/workflows/zap.yml), one per role and portal, made straight in the session store
so the scan does not have to get past the password and two-step pages.

    python .github/zap/sessions.py

Writes one line per role to zap-sessions.txt in the current folder: the role, then the Cookie header ZAP sends with every request.
Only for the throwaway database of a CI run: it adds signed-in people without passwords.
"""
import os
import sys
import time
from pathlib import Path

import django

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "phaema.settings")
django.setup()

from django.conf import settings  # noqa: E402  (after django.setup)
from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY, get_user_model  # noqa: E402
from django.contrib.auth.models import Group  # noqa: E402
from django.contrib.sessions.backends.db import SessionStore  # noqa: E402

from apps.core.roles import ADMINISTRATORS, CONTRIBUTORS, VIEWERS  # noqa: E402
from apps.maintenance import contractor_portal  # noqa: E402
from apps.maintenance.models import ContractorAccount  # noqa: E402
from apps.portal import access as portal_access  # noqa: E402
from apps.portal.models import PortalAccount  # noqa: E402

User = get_user_model()


def staff_session(user):
    session = SessionStore()
    session[SESSION_KEY] = str(user.pk)
    session[BACKEND_SESSION_KEY] = settings.AUTHENTICATION_BACKENDS[0]
    session[HASH_SESSION_KEY] = user.get_session_auth_hash()
    session.create()
    return session.session_key


def role_user(username, role):
    user, created = User.objects.get_or_create(username=username, defaults={"first_name": "ZAP", "last_name": role})
    if created:
        user.set_unusable_password()
        user.save()
    user.groups.set([Group.objects.get(name=role)])
    return user


cookie = settings.SESSION_COOKIE_NAME
lines = [
    ("administrator", staff_session(role_user("zap.administrator", ADMINISTRATORS))),
    # A demo surveyor who manages some properties and not others, so the "only your own" rules are exercised.
    ("surveyor", staff_session(User.objects.get(username="demo.amorgan"))),
    ("contributor", staff_session(role_user("zap.contributor", CONTRIBUTORS))),
    ("viewer", staff_session(role_user("zap.viewer", VIEWERS))),
]


def portal_session(session_key, seen_key, account):
    session = SessionStore()
    session[session_key] = account.pk
    session[seen_key] = int(time.time())
    session.create()
    return session.session_key


# The two portals for people outside the council, signed in as a demo tenant and a demo contractor.
tenant = PortalAccount.objects.filter(active=True).order_by("pk").first()
if tenant is not None:
    lines.append(("tenant", portal_session(portal_access.SESSION_KEY, portal_access.SEEN_KEY, tenant)))
contractor = ContractorAccount.objects.filter(active=True).order_by("pk").first()
if contractor is not None:
    lines.append(("contractor", portal_session(contractor_portal.SESSION_KEY, contractor_portal.SEEN_KEY, contractor)))

Path("zap-sessions.txt").write_text("".join(f"{role} {cookie}={key}\n" for role, key in lines))
print(f"Made {len(lines)} sessions: {', '.join(role for role, _ in lines)}")
