"""Email through the Brevo transactional API. Without BREVO_API_KEY, messages are logged instead."""
import html
import logging
import time

import httpx

from ..config import get_settings

log = logging.getLogger(__name__)
BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def send_email(to: str, subject: str, body: str, attempts: int = 3) -> bool:
    s = get_settings()
    if not to:
        return False
    if not s.brevo_api_key:
        log.info("[email not sent: no BREVO_API_KEY] to=%s subject=%s\n%s", to, subject, body)
        return True
    payload = {
        "sender": {"name": s.mail_from_name, "email": s.mail_from},
        "to": [{"email": to}],
        "subject": subject,
        "htmlContent": "<p>" + html.escape(body).replace("\n\n", "</p><p>").replace("\n", "<br>") + "</p>",
        "textContent": body,
    }
    for attempt in range(1, attempts + 1):  # UC-05 alternative flow 4a: retry the notification
        try:
            r = httpx.post(BREVO_URL, json=payload, headers={"api-key": s.brevo_api_key}, timeout=15)
            if r.status_code < 300:
                return True
            log.warning("Brevo returned %s: %s", r.status_code, r.text[:200])
        except httpx.HTTPError as e:
            log.warning("Email attempt %d failed: %s", attempt, e)
        time.sleep(2 ** attempt)
    log.error("Email to %s could not be sent after %d attempts", to, attempts)
    return False


def enquiry_received(name: str, email: str, question: str) -> None:
    send_email(email, "We have received your question - UniAssist",
               f"Dear {name},\n\nThank you for your question. It has been passed to KNUST staff, who will "
               f"reply to this email address.\n\nYour question:\n{question}\n\nUniAssist")
    admin = get_settings().admin_notify_email
    if admin:
        send_email(admin, "New UniAssist enquiry",
                   f"A new enquiry has been submitted by {name} ({email}):\n\n{question}\n\n"
                   f"Reply from the UniAssist dashboard.")


def enquiry_reply(name: str, email: str, question: str, reply: str) -> None:
    send_email(email, "Reply to your question - UniAssist",
               f"Dear {name},\n\n{reply}\n\nYour question:\n{question}\n\nKNUST (via UniAssist)")
