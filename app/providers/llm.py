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
    refresh_cache: bool = False,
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
    from app.enrich.learning import build_learning_recommendations
    from app.enrich.actions import build_action_queue
    from app.providers.restaurants import discover_miami_restaurants

    enrichment = build_learning_recommendations(emails, refresh_cache=refresh_cache)
    learning_queue = enrichment.get("learning_queue", [])
    hacking_lesson = enrichment.get("hacking_lesson")
    newsletter_highlights = enrichment.get("newsletter_highlights", [])
    newsletter_source = enrichment.get("newsletter_source")
    miami_eats = discover_miami_restaurants(limit=3)

    action_queue = build_action_queue(emails, events, now)

    # Simple Focus Plan: map top actions to hacking windows deterministically
    focus_plan = []
    for i, hw in enumerate(hacking_windows):
        if i < len(action_queue):
            focus_plan.append({"time": hw["time"], "task": action_queue[i]})

    # Dynamic health/family tips
    weekday_tips = [
        "Take a 10-minute walk after lunch; hydrate between clinics",
        "2-minute breathing exercise before first afternoon patient",
        "Stand and stretch between each patient block",
    ]
    weekend_tips = [
        "Plan a short outdoor activity with family",
        "Prep a healthy dinner; screen-light evening",
        "30-minute reading with kids; no screens after 21:00",
    ]
    is_weekend = now.weekday() >= 5
    tip_pool = weekend_tips if is_weekend else weekday_tips
    # Deterministic pick by day-of-year to avoid repetition
    day_idx = int(now.strftime("%j"))
    health_family = [tip_pool[day_idx % len(tip_pool)]]

    env = _jinja_env()
    tmpl = env.get_template("game_plan.html")
    html = tmpl.render(
        today_human=now.strftime("%A, %B %d, %Y"),
        timezone=timezone,
        emails=emails,
        events=events,
        priorities=priorities,
        action_queue=action_queue,
        focus_plan=focus_plan,
        hacking_windows=hacking_windows,
        calendar_notes=calendar_notes,
        learning_queue=learning_queue,
        hacking_lesson=hacking_lesson,
        newsletter_highlights=newsletter_highlights,
        newsletter_source=newsletter_source,
        miami_eats=miami_eats,
        health_family=health_family,
    )
    return html
