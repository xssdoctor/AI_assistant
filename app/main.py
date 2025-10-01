from __future__ import annotations

import os
from flask import Flask, jsonify, make_response
from dotenv import load_dotenv

from .auth import require_api_key
from .providers.gmail import fetch_recent_emails
from .providers.calendar import fetch_events
from .providers.llm import generate_plan_html
from .providers.llm_openai import generate_plan_via_openai_connectors
from .render.pdf import html_to_pdf
from .utils.time import now_tz, window_for_plan


load_dotenv()
app = Flask(__name__)


@app.get("/game-plan")
def game_plan():
    require_api_key()

    tz = os.getenv("TIMEZONE", "UTC")
    now = now_tz(tz)
    start, end = window_for_plan(now)

    accounts = [a.strip() for a in os.getenv(
        "GMAIL_ACCOUNT_LIST", "").split(",") if a.strip()]
    calendars = [c.strip() for c in os.getenv(
        "GCAL_CALENDAR_IDS", "").split(",") if c.strip()]

    persona = {
        "role": "clinical cardiologist + bug bounty hunter",
        "weekday_hacking_hours": 2.5,
        "weekend_hacking_hours": 2.5,
    }
    html = None

    # Primary path: Use GPT-5 with OpenAI connectors (Gmail + Google Calendar)
    # Connectors use OAuth tokens from local storage but OpenAI handles the API calls
    llm_provider = os.getenv("LLM_PROVIDER", "openai_connectors").lower()

    if llm_provider == "openai_connectors":
        # For connectors, we use the same accounts for both Gmail and Calendar
        # (they use the same OAuth credentials)
        html = generate_plan_via_openai_connectors(
            persona, tz, now, accounts, accounts)

    if not html:
        # Fallback path: Local Google API fetch + template rendering
        # Used if OpenAI connectors fail or LLM_PROVIDER set to "template"
        emails = fetch_recent_emails(accounts, start)
        events = fetch_events(calendars, start, end)
        html = generate_plan_html(persona, emails, events, tz, now)

    pdf = None
    if os.getenv("WEASYPRINT_ENABLED", "true").lower() in {"true", "1", "yes"}:
        pdf = html_to_pdf(html)

    if pdf:
        resp = make_response(pdf)
        resp.headers["Content-Type"] = "application/pdf"
        resp.headers[
            "Content-Disposition"] = f"inline; filename=game-plan-{now.strftime('%Y%m%d')}.pdf"
        return resp
    else:
        resp = make_response(html)
        resp.headers["Content-Type"] = "text/html; charset=utf-8"
        return resp


@app.get("/healthz")
def healthz():
    return jsonify({"ok": True})
