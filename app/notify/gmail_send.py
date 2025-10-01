from __future__ import annotations

import base64
import datetime as dt
import os
from email.message import EmailMessage
from typing import List, Optional

from app.google.services import get_gmail_service


def _first_sender_account(accounts: List[str]) -> Optional[str]:
    for acct in accounts:
        if get_gmail_service(acct):
            return acct
    return None


def send_plan_via_gmail(
    accounts: List[str],
    recipients: List[str],
    subject: str,
    body_text: str,
    pdf_bytes: Optional[bytes],
    html_text: Optional[str],
) -> Optional[str]:
    """Send the daily plan via Gmail API from the first account with a valid token.

    Returns the Gmail message id if successful, else None.
    """
    if not recipients:
        return None
    sender = _first_sender_account(accounts)
    if not sender:
        return None

    svc = get_gmail_service(sender)
    if not svc:
        return None

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg["Subject"] = subject

    # Prefer a simple text body with optional HTML alternative
    msg.set_content(body_text)
    if html_text:
        msg.add_alternative(html_text, subtype="html")

    # Attach PDF if available
    if pdf_bytes:
        filename = f"game-plan-{dt.datetime.now().strftime('%Y%m%d')}.pdf"
        msg.add_attachment(
            pdf_bytes,
            maintype="application",
            subtype="pdf",
            filename=filename,
        )

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    try:
        sent = (
            svc.users().messages().send(userId="me", body={"raw": raw}).execute()
        )
        return sent.get("id")
    except Exception:
        return None

