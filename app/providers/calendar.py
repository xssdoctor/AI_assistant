from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Optional

import os
from app.google.services import get_calendar_service
from .mcp import mcp_fetch_events


def fetch_events(calendar_ids: list[str], start: dt.datetime, end: dt.datetime) -> List[Dict[str, Any]]:
    """Fetch calendar events within [start, end] for the first configured account.

    Note: Calendar events belong to a user; we use the first account that has a token
    and then query across the provided calendar IDs.
    """
    if os.getenv("DATA_BACKEND", "google").lower() == "mcp":
        return mcp_fetch_events(calendar_ids, start, end)

    results: List[Dict[str, Any]] = []
    service = None
    # Pick the first account with a valid token
    from os import getenv

    accounts = [a.strip() for a in getenv("GMAIL_ACCOUNT_LIST", "").split(",") if a.strip()]
    for acct in accounts:
        service = get_calendar_service(acct)
        if service:
            break
    if not service:
        return results

    time_min = start.isoformat()
    time_max = end.isoformat()
    for cal_id in calendar_ids or ["primary"]:
        try:
            resp = (
                service.events()
                .list(
                    calendarId=cal_id,
                    timeMin=time_min,
                    timeMax=time_max,
                    singleEvents=True,
                    orderBy="startTime",
                    maxResults=50,
                )
                .execute()
            )
            for e in resp.get("items", []):
                start_str = e.get("start", {}).get("dateTime") or e.get("start", {}).get("date")
                end_str = e.get("end", {}).get("dateTime") or e.get("end", {}).get("date")
                # Convert to datetimes if possible; else store strings
                try:
                    start_dt = dt.datetime.fromisoformat(start_str)
                except Exception:
                    start_dt = start_str
                try:
                    end_dt = dt.datetime.fromisoformat(end_str)
                except Exception:
                    end_dt = end_str
                results.append(
                    {
                        "calendar_id": cal_id,
                        "id": e.get("id"),
                        "title": e.get("summary", "(no title)"),
                        "start": start_dt,
                        "end": end_dt,
                        "location": e.get("location"),
                        "notes": (e.get("description") or ""),
                    }
                )
        except Exception:
            continue

    return results
