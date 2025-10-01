from __future__ import annotations

import base64
import datetime as dt
import re
from typing import Any, Dict, List, Optional, Tuple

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


def _walk_parts(payload: Dict[str, Any]) -> List[Tuple[str, bytes]]:
    results: List[Tuple[str, bytes]] = []
    if not payload:
        return results
    mime = payload.get("mimeType", "")
    body = payload.get("body", {})
    data = body.get("data")
    if data:
        try:
            results.append((mime, base64.urlsafe_b64decode(data)))
        except Exception:
            pass
    for part in payload.get("parts", []) or []:
        results.extend(_walk_parts(part))
    return results


def _extract_best_body(payload: Dict[str, Any]) -> Dict[str, Optional[str]]:
    text: Optional[str] = None
    html: Optional[str] = None
    for mime, data in _walk_parts(payload):
        if not data:
            continue
        try:
            decoded = data.decode(errors="ignore")
        except Exception:
            continue
        if mime == "text/html" and not html:
            html = decoded
        elif mime == "text/plain" and not text:
            text = decoded
    if not (text or html) and payload.get("body", {}).get("data"):
        try:
            decoded = base64.urlsafe_b64decode(payload["body"]["data"]).decode(errors="ignore")
            if payload.get("mimeType") == "text/html":
                html = decoded
            else:
                text = decoded
        except Exception:
            pass
    return {"text": text, "html": html}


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


def fetch_latest_from_senders(accounts: List[str], senders: List[str], days: int = 30) -> List[Dict[str, Any]]:
    """Fetch the most recent message for each sender.

    Returns dicts including html/text bodies when available.
    """
    items: List[Dict[str, Any]] = []
    if os.getenv("DATA_BACKEND", "google").lower() == "mcp":
        # Not implemented for MCP in this helper; rely on connectors path
        return items
    since_q = f"newer_than:{days}d" if days else ""
    for sender in senders or []:
        found = None
        for acct in accounts or []:
            svc = get_gmail_service(acct)
            if not svc:
                continue
            try:
                q = f"from:{sender} {since_q}".strip()
                resp = svc.users().messages().list(userId="me", q=q, maxResults=1).execute()
                if not resp.get("messages"):
                    continue
                msg_id = resp["messages"][0]["id"]
                msg = svc.users().messages().get(userId="me", id=msg_id, format="full").execute()
                headers = _extract_headers(msg.get("payload", {}))
                snippet = msg.get("snippet", "")
                bodies = _extract_best_body(msg.get("payload", {}))
                links = _extract_links(snippet)
                found = {
                    "account": acct,
                    "sender": sender,
                    "thread_id": msg.get("threadId"),
                    "message_id": msg.get("id"),
                    "subject": headers.get("subject", "(no subject)"),
                    "from": headers.get("from", sender),
                    "snippet": snippet,
                    "links": links,
                    "html": bodies.get("html"),
                    "text": bodies.get("text"),
                }
                break
            except Exception:
                continue
        if found:
            items.append(found)
    return items


def fetch_messages_for_sender(
    accounts: List[str], sender: str, max_messages: int = 100
) -> List[Dict[str, Any]]:
    """Fetch up to `max_messages` recent messages from a given sender.

    Returns dicts with subject, from, snippet, links, html/text bodies.
    """
    items: List[Dict[str, Any]] = []
    if os.getenv("DATA_BACKEND", "google").lower() == "mcp":
        return items

    remaining = max(1, max_messages)
    for acct in accounts or []:
        svc = get_gmail_service(acct)
        if not svc:
            continue
        try:
            page_token = None
            while remaining > 0:
                page_size = min(remaining, 100)
                resp = (
                    svc.users()
                    .messages()
                    .list(userId="me", q=f"from:{sender}", maxResults=page_size, pageToken=page_token)
                    .execute()
                )
                msgs = resp.get("messages", [])
                if not msgs:
                    break
                for m in msgs:
                    if remaining <= 0:
                        break
                    full = svc.users().messages().get(userId="me", id=m["id"], format="full").execute()
                    headers = _extract_headers(full.get("payload", {}))
                    snippet = full.get("snippet", "")
                    bodies = _extract_best_body(full.get("payload", {}))
                    links = _extract_links(snippet)
                    items.append(
                        {
                            "account": acct,
                            "sender": sender,
                            "thread_id": full.get("threadId"),
                            "message_id": full.get("id"),
                            "subject": headers.get("subject", "(no subject)"),
                            "from": headers.get("from", sender),
                            "snippet": snippet,
                            "links": links,
                            "html": bodies.get("html"),
                            "text": bodies.get("text"),
                        }
                    )
                    remaining -= 1
                page_token = resp.get("nextPageToken")
                if not page_token:
                    break
            if items:
                break  # Use first account with messages
        except Exception:
            continue
    return items
