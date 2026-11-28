from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger("formpilot.email")
# Development/test outbox (console backend only) so flows can be exercised locally.
OUTBOX: list[dict] = []


def send_email(to: str, subject: str, body: str) -> None:
    s = get_settings()
    if s.email_backend == "console":
        OUTBOX.append({"to": to, "subject": subject, "body": body})
        del OUTBOX[:-50]
        log.info("[console email] to=%s subject=%s\n%s", to, subject, body)
        return
    msg = EmailMessage()
    msg["From"] = s.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as smtp:
        smtp.starttls()
        if s.smtp_username:
            smtp.login(s.smtp_username, s.smtp_password)
        smtp.send_message(msg)
