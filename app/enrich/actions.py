from __future__ import annotations

import datetime as dt
import re
from typing import Any, Dict, List


KEYWORD_RULES = [
    (re.compile(r"invoice|bill|payment|due|balance", re.I), "Review billing: {subject}"),
    (re.compile(r"mortgage|interest|escrow", re.I), "Confirm mortgage details: {subject}"),
    (re.compile(r"calendar|schedule|agenda|ekg", re.I), "Update calendar/attachments: {subject}"),
    (re.compile(r"grand\s*rounds|cme|webinar", re.I), "Decide attend/RSVP: {subject}"),
    (re.compile(r"results|labs|echo|ekg", re.I), "Check clinical results: {subject}"),
    (re.compile(r"tax|cpa|return", re.I), "Reply to CPA / provide docs: {subject}"),
]


def _trim_subject(s: str) -> str:
    s = re.sub(r"^\s*(re:|fw:|fwd:)\s*", "", s, flags=re.I)
    return s.strip()


def build_action_queue(emails: List[Dict[str, Any]], events: List[Dict[str, Any]], now: dt.datetime, max_items: int = 5) -> List[str]:
    actions: List[str] = []
    if not emails:
        return actions

    # Priority 1: direct keyword matches
    for m in emails:
        subject = _trim_subject(m.get("subject") or "")
        if not subject:
            continue
        for rx, templ in KEYWORD_RULES:
            if rx.search(subject) or rx.search(m.get("snippet") or ""):
                item = templ.format(subject=subject)
                if item not in actions:
                    actions.append(item)
                    break
        if len(actions) >= max_items:
            return actions

    # Priority 2: replies needed
    for m in emails:
        subj = _trim_subject(m.get("subject") or "")
        snip = (m.get("snippet") or "").lower()
        if any(x in snip for x in ["please", "can you", "let me know", "confirm", "need"]) and subj:
            item = f"Reply: {subj}"
            if item not in actions:
                actions.append(item)
        if len(actions) >= max_items:
            return actions

    # Priority 3: event preparation
    if events:
        upcoming = [e for e in events if isinstance(e.get("start"), dt.datetime) and e["start"] >= now]
        upcoming.sort(key=lambda e: e.get("start"))
        for e in upcoming[:2]:
            title = e.get("title") or "Event"
            item = f"Prepare for: {title}"
            if item not in actions:
                actions.append(item)
            if len(actions) >= max_items:
                break

    return actions

