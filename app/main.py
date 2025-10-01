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
from .notify.gmail_send import send_plan_via_gmail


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
    plan_path = ""

    # Primary path: Use GPT-5 with OpenAI connectors (Gmail + Google Calendar)
    # Connectors use OAuth tokens from local storage but OpenAI handles the API calls
    llm_provider = os.getenv("LLM_PROVIDER", "openai_connectors").lower()

    if llm_provider == "openai_connectors":
        app.logger.info("path=mcp action=generate via OpenAI connectors")
        # For connectors, we use the same accounts for both Gmail and Calendar
        # (they use the same OAuth credentials)
        html = generate_plan_via_openai_connectors(
            persona, tz, now, accounts, accounts)
        plan_path = "mcp"

    if not html:
        # Fallback path: Local Google API fetch + template rendering
        # Used if OpenAI connectors fail or LLM_PROVIDER set to "template"
        emails = fetch_recent_emails(accounts, start)
        events = fetch_events(calendars, start, end)
        plan_path = "google" if (emails or events) else "template"
        app.logger.info(
            "path=%s emails=%s events=%s rendering=template",
            plan_path,
            len(emails or []),
            len(events or []),
        )
        html = generate_plan_html(persona, emails, events, tz, now)

    pdf = None
    if os.getenv("WEASYPRINT_ENABLED", "true").lower() in {"true", "1", "yes"}:
        pdf = html_to_pdf(html)

    if pdf:
        resp = make_response(pdf)
        resp.headers["Content-Type"] = "application/pdf"
        resp.headers[
            "Content-Disposition"] = f"inline; filename=game-plan-{now.strftime('%Y%m%d')}.pdf"
        resp.headers["X-Plan-Path"] = plan_path or "unknown"
        if 'emails' in locals():
            resp.headers["X-Emails"] = str(len(emails or []))
            resp.headers["X-Events"] = str(len(events or []))
        return resp
    else:
        resp = make_response(html)
        resp.headers["Content-Type"] = "text/html; charset=utf-8"
        resp.headers["X-Plan-Path"] = plan_path or "unknown"
        if 'emails' in locals():
            resp.headers["X-Emails"] = str(len(emails or []))
            resp.headers["X-Events"] = str(len(events or []))
        return resp


@app.get("/healthz")
def healthz():
    return jsonify({"ok": True})


@app.get("/game-plan/email")
def game_plan_email():
    require_api_key()

    tz = os.getenv("TIMEZONE", "UTC")
    now = now_tz(tz)
    start, end = window_for_plan(now)

    accounts = [a.strip() for a in os.getenv("GMAIL_ACCOUNT_LIST", "").split(",") if a.strip()]
    calendars = [c.strip() for c in os.getenv("GCAL_CALENDAR_IDS", "").split(",") if c.strip()]
    recipients = [r.strip() for r in os.getenv("REPORT_RECIPIENTS", "").split(",") if r.strip()]

    persona = {
        "role": "clinical cardiologist + bug bounty hunter",
        "weekday_hacking_hours": 2.5,
        "weekend_hacking_hours": 2.5,
    }

    # Try connectors path first if configured
    html = None
    llm_provider = os.getenv("LLM_PROVIDER", "openai_connectors").lower()
    if llm_provider == "openai_connectors":
        app.logger.info("path=mcp action=generate via OpenAI connectors for email")
        html = generate_plan_via_openai_connectors(persona, tz, now, accounts, accounts)

    # Fallback to local fetch + template
    if not html:
        emails = fetch_recent_emails(accounts, start)
        events = fetch_events(calendars, start, end)
        app.logger.info(
            "path=%s emails=%s events=%s rendering=template for email",
            "google" if (emails or events) else "template",
            len(emails or []),
            len(events or []),
        )
        html = generate_plan_html(persona, emails, events, tz, now)

    # Render PDF if possible
    pdf = None
    if os.getenv("WEASYPRINT_ENABLED", "true").lower() in {"true", "1", "yes"}:
        pdf = html_to_pdf(html)

    subject = f"Daily Game Plan — {now.strftime('%Y-%m-%d')}"
    body_text = "Attached is your daily Game Plan."

    msg_id = send_plan_via_gmail(accounts, recipients, subject, body_text, pdf, html if not pdf else None)

    ok = bool(msg_id)
    status = {
        "ok": ok,
        "message_id": msg_id,
        "recipients": recipients,
        "pdf": bool(pdf),
    }
    return jsonify(status), (200 if ok else 500)
