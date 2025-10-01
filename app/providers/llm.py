from __future__ import annotations

import datetime as dt
import os
from typing import Any, Dict, List
from jinja2 import Environment, FileSystemLoader, select_autoescape


def _jinja_env() -> Environment:
    base_path = os.path.join(os.path.dirname(__file__), "..", "render", "templates")
    loader = FileSystemLoader(os.path.abspath(base_path))
    env = Environment(loader=loader, autoescape=select_autoescape(["html", "xml"]))
    return env


def generate_plan_html(
    persona: Dict[str, Any],
    emails: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    timezone: str,
    now: dt.datetime,
) -> str:
    """Stub implementation that composes a reasonable plan via template.
    Replace this with a call to an LLM that produces structured sections.
    """
    # Simple heuristics to populate sections until LLM is wired.
    priorities = [
        "Clinic prep on upcoming patients (review imaging/labs)",
        "Bug bounty: audit auth/session flows on current target",
        "Respond to key admin emails (block 15m)",
    ]

    hacking_windows = [
        {"time": "07:30–07:50", "focus": "Plan test cases for auth flows"},
        {"time": "12:10–12:30", "focus": "Triage new reports / reading"},
        {"time": "15:45–16:15", "focus": "Implement quick checks + notes"},
    ]

    calendar_notes = [
        "Bring stethoscope + review 10:00 and 11:30 echo summaries",
        "Leave 10m early for 14:00 to find parking",
    ]

    # Extract a lightweight learning queue from email links
    learning_queue = []
    for m in emails[:5]:
        for url in (m.get("links") or [])[:2]:
            learning_queue.append({"title": None, "url": url})
            if len(learning_queue) >= 5:
                break
        if len(learning_queue) >= 5:
            break

    health_family = [
        "Short walk after lunch; hydrate between clinics",
        "Evening wind-down with family; no screens after 21:30",
    ]

    env = _jinja_env()
    tmpl = env.get_template("game_plan.html")
    html = tmpl.render(
        today_human=now.strftime("%A, %B %d, %Y"),
        timezone=timezone,
        emails=emails,
        events=events,
        priorities=priorities,
        hacking_windows=hacking_windows,
        calendar_notes=calendar_notes,
        learning_queue=learning_queue,
        health_family=health_family,
    )
    return html

