from __future__ import annotations

import datetime as dt
import os
from typing import Any, Dict, Optional


def _system_prompt() -> str:
    return (
        "You are a focused daily-planning assistant for a clinical cardiologist who also participates in bug bounty hunting. "
        "Use Gmail and Google Calendar connectors to: (1) fetch emails from the last 12 hours, (2) fetch events from now-12h to now+24h. "
        "Produce a concise daily plan. Output HTML only with sections: Today at a Glance, Top Priorities, Hacking Windows, Inbox Highlights, "
        "Calendar Notes, Learning Queue, Health & Family. Avoid sensitive identifiers."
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
        resp = client.responses.create(
            model=model,
            input=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            tools=tools,
            temperature=0.2,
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
