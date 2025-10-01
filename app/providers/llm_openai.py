from __future__ import annotations

import datetime as dt
import os
from typing import Any, Dict, Optional


def _system_prompt() -> str:
    return (
        "# IDENTITY and PURPOSE\n\n"
        "You generate a high-signal, link-rich daily Game Plan for a clinical cardiologist who also does bug bounty. "
        "You must curate ONLY from data fetched via MCP connectors. Remove boilerplate (unsubscribe/privacy) and avoid sensitive identifiers.\n\n"
        "# MUST-USE CONNECTORS\n\n"
        "- Gmail: connector_gmail (ID: connector_gmail).\n"
        "- Google Calendar: connector_googlecalendar (ID: connector_googlecalendar).\n"
        "You MUST use connector_gmail to search the mailbox (not limited to recent messages) for newsletters from these senders: "
        "drop@disclosed.news and critical-thinking@mail.beehiiv.com. Extract their article links and choose one strong hacking article/technique for today.\n\n"
        "# STEPS\n\n"
        "- Fetch emails via connector_gmail, including historical as needed; fetch events via connector_googlecalendar (now-12h to now+24h).\n"
        "- Build Inbox Highlights (3–6): Only high-signal items. EACH item includes a clickable <a href> and a 1–2 sentence summary.\n"
        "- Build Top Priorities (3–5): Outcome-oriented bullets grounded in emails/events/context.\n"
        "- Build Action Queue (4–7): Concrete next steps from emails/events (reply, review, confirm, prepare).\n"
        "- Build Focus Plan (3–6): Map available hacking windows to top actions with explicit times.\n"
        "- Build Calendar Notes (2–4): Prep/travel/materials for today’s events.\n"
        "- Today’s Hacking Lesson (always): MUST be sourced from newsletter content found via connector_gmail (Disclosed or Critical Thinking). Provide title with link and 3–5 key takeaways. Include a 'Source: …' line.\n"
        "- Newsletter Highlights (2–4): Clickable links with concise labels from newsletter content (no marketing).\n"
        "- Learning Queue (3–5): Clickable links with 1-line rationale each, favoring security.\n"
        "- Health & Family (1–2): Brief tailored tips for weekday/weekend.\n\n"
        "# OUTPUT INSTRUCTIONS\n\n"
        "- Output HTML only (no markdown, no code blocks).\n"
        "- Use EXACTLY this section order and headings: Today at a Glance; Top Priorities; Action Queue; Focus Plan; Inbox Highlights; Calendar Notes; Today’s Hacking Lesson; Newsletter Highlights; Learning Queue; Health & Family.\n"
        "- Requirements: Today at a Glance: 1 short paragraph OR 3–5 bullets. Top Priorities: 3–5 bullets. Action Queue: 4–7 bullets. Focus Plan: 3–6 blocks with <strong>HH:MM–HH:MM</strong>: Task. Inbox Highlights: 3–6 clickable items with 1–2 sentence summaries; remove boilerplate. Calendar Notes: 2–4 bullets. Today’s Hacking Lesson: MUST be from Disclosed/Critical Thinking via connector_gmail; include <a href> + 3–5 takeaways + 'Source: …'. Newsletter Highlights: 2–4 links. Learning Queue: 3–5 links with rationale. Health & Family: 1–2 bullets.\n"
        "- General: No duplicates across sections; no placeholders; avoid sensitive identifiers; every referenced resource includes a clickable link.\n"
    )


def _user_prompt(timezone: str, now: dt.datetime) -> str:
    return (
        f"Current time: {now.isoformat()} TZ={timezone}. Keep weekday hacking windows to ~2–3h total in short blocks. "
        f"On weekends, bias to lightweight learning."
    )


def generate_plan_via_openai_mcp(persona: Dict[str, Any], timezone: str, now: dt.datetime) -> Optional[str]:
    """Generate a Game Plan via OpenAI with Gmail and Google Calendar connectors.

    Attempts the Responses API with connector tools; falls back to Chat Completions.
    Returns HTML on success, or None to allow server-side fallback.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    connector_gmail = os.getenv("CONNECTOR_GMAIL_ID", "connector_gmail")
    connector_calendar = os.getenv("CONNECTOR_GOOGLECALENDAR_ID", "connector_googlecalendar")

    system = _system_prompt()
    user = _user_prompt(timezone, now)

    # Try Responses API with connectors first
    try:
        from openai import OpenAI  # type: ignore

        client = OpenAI(api_key=api_key)
        tools = [
            {"type": "connector", "connector": {"id": connector_gmail}},
            {"type": "connector", "connector": {"id": connector_calendar}},
        ]
        # If using GPT-5, set reasoning + verbosity and require the allowed tools
        tool_choice = {
            "type": "allowed_tools",
            "mode": "required",
            "tools": [
                {"type": "connector", "connector": {"id": connector_gmail}},
                {"type": "connector", "connector": {"id": connector_calendar}},
            ],
        }
        kwargs = {}
        if model.startswith("gpt-5"):
            kwargs["reasoning"] = {"effort": os.getenv("OPENAI_REASONING_EFFORT", "medium")}
            kwargs["text"] = {"verbosity": os.getenv("OPENAI_TEXT_VERBOSITY", "high")}

        resp = client.responses.create(
            model=model,
            input=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            tools=tools,
            tool_choice=tool_choice,
            **kwargs,
        )
        content = getattr(resp, "output_text", None)
        if content and isinstance(content, str) and "<html" in content.lower():
            return content
    except Exception:
        pass

    # Fallback: Chat Completions (may rely on account-level connectors)
    try:
        import openai  # type: ignore

        openai.api_key = api_key
        resp = openai.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.2,
        )
        content = resp.choices[0].message.content if resp and resp.choices else None
        if content and "<html" in content.lower():
            return content
    except Exception:
        pass

    return None


def generate_plan_via_openai_connectors(
    persona: Dict[str, Any],
    timezone: str,
    now: dt.datetime,
    gmail_accounts,  # unused in this wrapper; connectors handle auth at account level
    calendar_accounts,  # unused
):
    """Compatibility wrapper for existing imports in app.main.

    Delegates to generate_plan_via_openai_mcp which uses the Responses API
    with connector tools, then falls back to chat completions.
    """
    return generate_plan_via_openai_mcp(persona, timezone, now)


def _condense_emails(emails: list[dict], limit_threads: int = 12, limit_links_per: int = 2) -> list[dict]:
    items = []
    for m in emails[:limit_threads]:
        items.append({
            "subject": m.get("subject"),
            "from": m.get("from"),
            "snippet": m.get("snippet"),
            "links": (m.get("links") or [])[:limit_links_per],
        })
    return items


def _condense_events(events: list[dict], limit_events: int = 10) -> list[dict]:
    import datetime as _dt
    out = []
    for e in events[:limit_events]:
        start = e.get("start")
        end = e.get("end")
        def _fmt(x):
            if isinstance(x, _dt.datetime):
                return x.isoformat()
            return str(x)
        out.append({
            "title": e.get("title"),
            "start": _fmt(start),
            "end": _fmt(end),
            "location": e.get("location"),
            "notes": e.get("notes"),
        })
    return out


def generate_plan_via_openai_local(
    persona: Dict[str, Any],
    timezone: str,
    now: dt.datetime,
    emails: list[dict],
    events: list[dict],
) -> Optional[str]:
    """Generate the entire HTML plan by sending local data to OpenAI (no connectors).

    This path ensures the AI filters and curates inbox + calendar content.
    Always requires OPENAI_API_KEY; uses Responses API when available.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    # Enrichment to guarantee an article lesson and highlights
    try:
        from app.enrich.learning import build_learning_recommendations, get_newsletter_catalog
        enrichment = build_learning_recommendations(emails, refresh_cache=False)
        accounts = [a.strip() for a in os.getenv("GMAIL_ACCOUNT_LIST", "").split(",") if a.strip()]
        senders_raw = os.getenv("NEWSLETTER_SENDERS", "drop@disclosed.news,critical-thinking@mail.beehiiv.com")
        senders = [s.strip() for s in senders_raw.split(",") if s.strip()]
        catalog = get_newsletter_catalog(accounts, senders, max_messages=int(os.getenv("NEWSLETTER_MAX_MESSAGES", "80")))
    except Exception:
        enrichment = {"hacking_lesson": None, "learning_queue": [], "newsletter_highlights": []}
        catalog = []

    # Provide suggested hacking windows to help the model build a Focus Plan
    hacking_windows = [
        {"time": "07:30–07:50"},
        {"time": "12:10–12:30"},
        {"time": "15:45–16:15"},
    ]

    condensed = {
        "persona": persona,
        "now": now.isoformat(),
        "timezone": timezone,
        "emails": _condense_emails(emails),
        "events": _condense_events(events),
        "enrichment": enrichment,
        "newsletter_catalog": catalog[:20],
        "hacking_windows": hacking_windows,
    }

    sys_prompt = (
        "You are a clinical productivity and bug bounty planning assistant. "
        "Given emails, calendar events, enrichment, a newsletter catalog, and hacking windows, produce a concise, high-signal HTML plan following the required sections and counts. "
        "Hard constraints: One 'Today’s Hacking Lesson' with 3–5 bullet takeaways; Inbox Highlights 3–6 items with <a href> and 1–2 sentence summaries; Focus Plan 3–6 time blocks using provided windows; no placeholders; valid HTML only."
    )

    user_prompt = (
        "Use the provided JSON strictly as the only source of truth. "
        "Prefer bug bounty/security content for hacking sections; include cardiology/admin items only if actionable. "
        "Omit unsubscribe/privacy/footer boilerplate. Avoid quoting long legal footers. "
        "Every item that references an article/resource MUST include a clickable <a href> link using the best available URL. "
        "If a section has too many candidates, pick the highest-signal items first and cap counts as specified."
    )

    import json as _json
    content_json = _json.dumps(condensed, ensure_ascii=False)

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # Try Responses API first
    try:
        from openai import OpenAI  # type: ignore

        client = OpenAI(api_key=api_key)
        kwargs = {}
        if model.startswith("gpt-5"):
            kwargs["reasoning"] = {"effort": os.getenv("OPENAI_REASONING_EFFORT", "medium")}
            kwargs["text"] = {"verbosity": os.getenv("OPENAI_TEXT_VERBOSITY", "high")}

        resp = client.responses.create(
            model=model,
            input=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
                {"role": "user", "content": f"JSON:\n{content_json}"},
            ],
            **kwargs,
        )
        out = getattr(resp, "output_text", None)
        if out and "<html" in out.lower():
            return out
    except Exception:
        pass

    # Fallback to Chat Completions
    try:
        import openai  # type: ignore

        openai.api_key = api_key
        resp = openai.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
                {"role": "user", "content": f"JSON:\n{content_json}"},
            ],
            temperature=0.2,
        )
        content = resp.choices[0].message.content if resp and resp.choices else None
        if content and "<html" in content.lower():
            return content
    except Exception:
        pass

    return None

    input_prompt = f"""Generate my daily Game Plan for:

CURRENT TIME: {now.strftime('%A, %B %d, %Y at %I:%M %p')} ({timezone})
DAY TYPE: {day_type.upper()}

TIME WINDOW FOR DATA:
- Emails: From {twelve_hours_ago.strftime('%Y-%m-%d %H:%M')} to now (last 12 hours)
- Calendar: From {twelve_hours_ago.strftime('%Y-%m-%d %H:%M')} to {twenty_four_hours_ahead.strftime('%Y-%m-%d %H:%M')} (36 hour window)

ACCOUNTS TO CHECK:
- Gmail: {gmail_accounts_str}
- Calendars: {calendar_accounts_str}

INSTRUCTIONS:
1. Use the Gmail connector to search for recent emails from the last 12 hours
2. Use the Google Calendar connector to search for events in the 36-hour window
3. Analyze all the data you retrieve
4. Generate a complete HTML daily Game Plan following the format in the system prompt

Start by fetching the data, then produce the HTML."""

    try:
        # Call GPT-5 using Responses API with connectors
        # NOTE: This uses responses.create(), not chat.completions.create()
        response = client.responses.create(
            model=model,
            tools=tools,
            input=input_prompt,
            modalities=["text"],
            temperature=0.2,
            max_output_tokens=8000,
        )

        # Extract text output from response
        # Responses API returns output_text field with the final text
        content = response.output_text if response and hasattr(
            response, 'output_text') else None

        if content:
            # Clean up any markdown code blocks if model ignored instructions
            if "```html" in content:
                content = content.split("```html")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            # Validate it looks like HTML
            if "<html" in content.lower() or "<div" in content.lower():
                return content
            else:
                print(
                    f"Response doesn't look like HTML. First 200 chars: {content[:200]}")

        return None

    except Exception as e:
        # Log error but don't expose details to caller
        import traceback
        print(f"Error generating plan via OpenAI connectors: {e}")
        traceback.print_exc()
        return None
