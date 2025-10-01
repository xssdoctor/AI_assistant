from __future__ import annotations

import os
from flask import Flask, jsonify, make_response, request
from dotenv import load_dotenv

from .auth import require_api_key
from .providers.gmail import fetch_recent_emails
from .providers.calendar import fetch_events
from .providers.llm import generate_plan_html
from .providers.llm_openai import generate_plan_via_openai_connectors, generate_plan_via_openai_local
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
    refresh = request.args.get("refresh") in {"1", "true", "yes"}
    html = None
    plan_path = ""
    refresh = request.args.get("refresh") in {"1", "true", "yes"}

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
    elif llm_provider == "openai_local":
        # Fetch locally then let OpenAI curate and render the plan
        emails = fetch_recent_emails(accounts, start)
        events = fetch_events(calendars, start, end)
        app.logger.info("path=openai_local emails=%s events=%s", len(emails or []), len(events or []))
        html = generate_plan_via_openai_local(persona, tz, now, emails, events)
        plan_path = "openai_local"

    if not html:
        # If AI-only is enforced, do not fall back to template rendering
        if os.getenv("AI_CURATION_ONLY", "false").lower() in {"true", "1", "yes"}:
            app.logger.error("ai_curation_unavailable provider=%s", llm_provider)
            return jsonify({
                "ok": False,
                "error": "AI curation unavailable. Set OPENAI_API_KEY and choose LLM_PROVIDER=openai_local or openai_connectors.",
            }), 503

        # Fallback path: Local Google API fetch + template rendering
        emails = fetch_recent_emails(accounts, start)
        events = fetch_events(calendars, start, end)
        plan_path = "google" if (emails or events) else "template"
        app.logger.info(
            "path=%s emails=%s events=%s rendering=template refresh=%s",
            plan_path,
            len(emails or []),
            len(events or []),
            refresh,
        )
        html = generate_plan_html(persona, emails, events, tz, now, refresh_cache=refresh)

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
    refresh = request.args.get("refresh") in {"1", "true", "yes"}

    # Try connectors path first if configured
    html = None
    llm_provider = os.getenv("LLM_PROVIDER", "openai_connectors").lower()
    if llm_provider == "openai_connectors":
        app.logger.info("path=mcp action=generate via OpenAI connectors for email")
        html = generate_plan_via_openai_connectors(persona, tz, now, accounts, accounts)

    # Fallback to local fetch + template
    if not html:
        if os.getenv("AI_CURATION_ONLY", "false").lower() in {"true", "1", "yes"}:
            app.logger.error("ai_curation_unavailable provider=%s (email)", llm_provider)
            return jsonify({
                "ok": False,
                "error": "AI curation unavailable. Set OPENAI_API_KEY and choose LLM_PROVIDER=openai_local or openai_connectors.",
            }), 503

        emails = fetch_recent_emails(accounts, start)
        events = fetch_events(calendars, start, end)
        app.logger.info(
            "path=%s emails=%s events=%s rendering=template for email refresh=%s",
            "google" if (emails or events) else "template",
            len(emails or []),
            len(events or []),
            refresh,
        )
        html = generate_plan_html(persona, emails, events, tz, now, refresh_cache=refresh)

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
