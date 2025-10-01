from __future__ import annotations

import datetime as dt
import re
from typing import Any, Dict, List, Optional

import os
from app.google.services import get_gmail_service
from .mcp import mcp_fetch_recent_emails


_URL_RE = re.compile(r"https?://\S+")


def _extract_headers(payload: dict) -> dict:
    headers = {h.get("name", ""): h.get("value", "") for h in payload.get("headers", [])}
    return {
        "subject": headers.get("Subject", "(no subject)"),
        "from": headers.get("From", ""),
        "date": headers.get("Date", ""),
    }


def _extract_links(snippet: str) -> list[str]:
    return [m.group(0).rstrip(").,;:") for m in _URL_RE.finditer(snippet or "")][:5]


def fetch_recent_emails(accounts: list[str], since: dt.datetime) -> List[Dict[str, Any]]:
    """Fetch recent emails across accounts using Gmail API (readonly).

    Returns a lightweight normalized list suitable for prompting and rendering.
    If a given account has no token or errors, it is skipped.
    """
    if os.getenv("DATA_BACKEND", "google").lower() == "mcp":
        return mcp_fetch_recent_emails(accounts, since)

    results: List[Dict[str, Any]] = []
    q = f"newer_than:{int((dt.datetime.now(since.tzinfo) - since).total_seconds() // 3600)}h"
    for acct in accounts:
        svc = get_gmail_service(acct)
        if not svc:
            continue
        try:
            resp = svc.users().messages().list(userId="me", q=q, maxResults=50).execute()
            for m in resp.get("messages", []):
                msg = svc.users().messages().get(userId="me", id=m["id"], format="metadata", metadataHeaders=["Subject", "From", "Date"]).execute()
                headers = _extract_headers(msg.get("payload", {}))
                snippet = msg.get("snippet", "")
                links = _extract_links(snippet)
                results.append(
                    {
                        "account": acct,
                        "thread_id": msg.get("threadId"),
                        "message_id": msg.get("id"),
                        "subject": headers["subject"],
                        "from": headers["from"],
                        "snippet": snippet,
                        "links": links,
                        # We lack exact datetime reliably without parsing headers; leave None or parse if needed
                        "received_at": None,
                    }
                )
        except Exception:
            continue

    return results
