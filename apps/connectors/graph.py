# SPDX-License-Identifier: AGPL-3.0-or-later
"""Microsoft 365 through Microsoft Graph: email from the council's shared mailbox (stage 2) and entries in a shared
Outlook calendar (stage 3).

PHAEMA signs in as itself (the OAuth client credentials flow), not as a person, using an app registration in the
council's Microsoft Entra ID. The installer puts its details in the server settings file; an administrator then
ticks the stage in Module settings. Both need the IT team to limit the app to the one mailbox (see the technical
manual), because Mail.Send and Calendars.ReadWrite on their own reach every mailbox in the organisation.

Only standard library HTTP is used, as for single sign-on.
"""
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.cache import cache

log = logging.getLogger(__name__)

GRAPH = "https://graph.microsoft.com/v1.0"
TIMEOUT = 20
# Graph accepts a message of up to about 4 MB in one sendMail call; attachments are base64, a third larger.
MAX_ATTACHMENTS = 3 * 1024 * 1024


class GraphError(Exception):
    """Microsoft 365 refused or could not be reached. The message is safe to show to an administrator."""


def tenant():
    if settings.PHAEMA_M365_TENANT_ID:
        return settings.PHAEMA_M365_TENANT_ID
    # Single sign-on's issuer is https://login.microsoftonline.com/<tenant ID>/v2.0
    issuer = settings.PHAEMA_SSO_ISSUER
    if issuer.startswith("https://login.microsoftonline.com/"):
        return issuer.split("/")[3]
    return ""


def client_id():
    return settings.PHAEMA_M365_CLIENT_ID or settings.PHAEMA_SSO_CLIENT_ID


def client_secret():
    return settings.PHAEMA_M365_CLIENT_SECRET or settings.PHAEMA_SSO_CLIENT_SECRET


def mailbox():
    return settings.PHAEMA_M365_MAILBOX


def calendar_mailbox():
    return settings.PHAEMA_M365_CALENDAR_MAILBOX or settings.PHAEMA_M365_MAILBOX


def configured():
    """The installer has given PHAEMA an app registration and a mailbox."""
    return bool(tenant() and client_id() and client_secret() and mailbox())


def mail_on():
    from apps.core.models import ModuleSettings

    return configured() and ModuleSettings.load().m365_mail_enabled


def calendar_on():
    from apps.core.models import ModuleSettings

    return bool(configured() and calendar_mailbox() and ModuleSettings.load().m365_calendar_enabled)


def _token():
    """An app-only access token, kept until shortly before it runs out."""
    key = f"m365-token:{tenant()}:{client_id()}"
    token = cache.get(key)
    if token:
        return token
    url = f"https://login.microsoftonline.com/{urllib.parse.quote(tenant())}/oauth2/v2.0/token"
    body = urllib.parse.urlencode({
        "client_id": client_id(), "client_secret": client_secret(), "grant_type": "client_credentials",
        "scope": "https://graph.microsoft.com/.default",
    }).encode()
    found = _send(urllib.request.Request(url, data=body, method="POST"), "sign in to Microsoft 365")
    token = found.get("access_token")
    if not token:
        raise GraphError("Microsoft 365 did not give PHAEMA an access token. Check the app registration.")
    cache.set(key, token, max(60, int(found.get("expires_in", 3600)) - 300))
    return token


def _send(request, doing):
    request.add_header("Accept", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310 - fixed https addresses
            raw = response.read()
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", "replace")[:600]
        log.warning("Microsoft 365 refused to %s: %s %s", doing, err.code, detail)
        try:
            message = json.loads(detail).get("error", {})
            message = message.get("message") if isinstance(message, dict) else json.loads(detail).get(
                "error_description", "")
        except ValueError:
            message = ""
        raise GraphError(f"Microsoft 365 refused to {doing} ({err.code}). {message or ''}".strip()) from err
    except (urllib.error.URLError, TimeoutError) as err:
        log.warning("Could not reach Microsoft 365 to %s: %s", doing, err)
        raise GraphError(f"Microsoft 365 could not be reached to {doing}. Please try again later.") from err
    return json.loads(raw.decode("utf-8")) if raw else {}


def call(method, path, payload=None, doing="reach Microsoft 365", retry=True):
    """Call Graph as PHAEMA. path starts with /users/... Retries once after a pause when Graph says it is busy."""
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(GRAPH + path, data=data, method=method)  # noqa: S310 - fixed https address
    request.add_header("Authorization", f"Bearer {_token()}")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        return _send(request, doing)
    except GraphError as err:
        if retry and ("(429)" in str(err) or "(503)" in str(err)):
            time.sleep(5)
            return call(method, path, payload, doing, retry=False)
        raise


def user_path(address):
    return "/users/" + urllib.parse.quote(address, safe="@.")


# ---------------------------------------------------------------- stage 2: email

def send_mail(to, subject, body, cc=(), bcc=(), reply_to=(), html=None, attachments=()):
    """Send one email from the council's shared mailbox. attachments are (name, bytes, content type)."""
    import base64

    def people(addresses):
        return [{"emailAddress": {"address": a}} for a in addresses]

    total = sum(len(content) for _name, content, _type in attachments)
    if total > MAX_ATTACHMENTS:
        raise GraphError("The attachments are too large to send through Microsoft 365 in one email (3 MB).")
    message = {
        "subject": subject,
        "body": {"contentType": "HTML" if html else "Text", "content": html or body},
        "toRecipients": people(to),
    }
    if cc:
        message["ccRecipients"] = people(cc)
    if bcc:
        message["bccRecipients"] = people(bcc)
    if reply_to:
        message["replyTo"] = people(reply_to)
    if attachments:
        message["attachments"] = [{
            "@odata.type": "#microsoft.graph.fileAttachment", "name": name, "contentType": ctype,
            "contentBytes": base64.b64encode(content).decode(),
        } for name, content, ctype in attachments]
    call("POST", user_path(mailbox()) + "/sendMail", {"message": message, "saveToSentItems": True},
         doing="send an email from " + mailbox())


# ---------------------------------------------------------------- stage 3: shared calendar

def calendar_events_path():
    return user_path(calendar_mailbox()) + "/calendar/events"
