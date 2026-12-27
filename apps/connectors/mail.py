# SPDX-License-Identifier: AGPL-3.0-or-later
"""PHAEMA's email backend: the council's Microsoft 365 shared mailbox when that is switched on (Microsoft 365
stage 2), otherwise the server's own mail settings (SMTP, or the log when none are set).

The choice is made for each batch of emails, so ticking or unticking the option in Module settings takes effect at
once, without restarting PHAEMA. If Microsoft 365 refuses an email it is not quietly sent another way: the error is
logged and, where the caller asked, raised, so emails are never sent from an unexpected address."""
import logging

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend
from django.utils.module_loading import import_string

from . import graph

log = logging.getLogger(__name__)


def _fallback(**kwargs):
    return import_string(settings.PHAEMA_FALLBACK_EMAIL_BACKEND)(**kwargs)


def _made_up(address):
    """The demonstration people's addresses. No mail server accepts them, and trying again and again makes a sender
    look like a spammer."""
    return address.rsplit("@", 1)[-1].strip(" >").lower() in ("example.org", "example.com", "example.net")


class EmailBackend(BaseEmailBackend):
    def __init__(self, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently)
        self._kwargs = kwargs

    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        if settings.PHAEMA_DEMO_SITE:
            pretend = [m for m in email_messages if all(_made_up(a) for a in m.recipients())]
            if pretend:
                log.info("%s email(s) to the demonstration's made-up people not sent", len(pretend))
                real = [m for m in email_messages if m not in pretend]
                return len(pretend) + (self.send_messages(real) or 0 if real else 0)
        if not graph.mail_on():
            return _fallback(fail_silently=self.fail_silently, **self._kwargs).send_messages(email_messages)
        sent = 0
        for message in email_messages:
            try:
                graph.send_mail(**_parts(message))
                sent += 1
            except graph.GraphError:
                log.exception("Email %r was not sent through Microsoft 365", message.subject)
                if not self.fail_silently:
                    raise
        return sent


def _parts(message):
    html = None
    for content, mimetype in getattr(message, "alternatives", []) or []:
        if mimetype == "text/html":
            html = content
    attachments = []
    for item in message.attachments:
        if isinstance(item, tuple):  # (filename, content, mimetype)
            name, content, ctype = item
            if isinstance(content, str):
                content = content.encode("utf-8")
            attachments.append((name or "attachment", content, ctype or "application/octet-stream"))
        else:  # a MIME part
            attachments.append((item.get_filename() or "attachment", item.get_payload(decode=True) or b"",
                                item.get_content_type()))
    return {"to": list(message.to), "subject": message.subject, "body": message.body, "cc": list(message.cc),
            "bcc": list(message.bcc), "reply_to": list(message.reply_to), "html": html, "attachments": attachments}
