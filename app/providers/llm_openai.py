from __future__ import annotations

import datetime as dt
import json
import os
from typing import Any, Dict, List, Optional


def generate_plan_via_openai_connectors(
    persona: Dict[str, Any],
    timezone: str,
    now: dt.datetime,
    gmail_accounts: List[str],
    calendar_accounts: List[str],
) -> Optional[str]:
    """Generate a Game Plan via OpenAI GPT-5 with Gmail and Google Calendar connectors.

    Requirements:
    - OPENAI_API_KEY set and valid
    - OAuth tokens for Gmail and Calendar accounts (via google_oauth_bootstrap.py)
    - Tokens must have required scopes: gmail.modify, calendar.events, userinfo.email, userinfo.profile
    - Environment variables:
      - OPENAI_MODEL (default: "gpt-5")

    Architecture:
    - Uses OpenAI Responses API with connectors (not Chat Completions API)
    - Fetches fresh OAuth access tokens for each account
    - Passes tokens to OpenAI connectors via authorization field
    - GPT-5 calls Google APIs via connectors and generates HTML output

    Args:
    - persona: User persona/context dict
    - timezone: Timezone string (e.g., "America/Los_Angeles")
    - now: Current datetime
    - gmail_accounts: List of Gmail account emails
    - calendar_accounts: List of Gmail account emails that have calendar access

    Returns:
    - HTML string with the daily Game Plan, or None if generation fails
    """
    try:
        from openai import OpenAI
    except ImportError:
        print("OpenAI library not installed")
        return None

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("OPENAI_API_KEY not set")
        return None

    client = OpenAI(api_key=api_key)
    model = os.getenv("OPENAI_MODEL", "gpt-5")

    # Get OAuth access tokens for connectors
    from ..google.services import get_access_token

    # Get access token from first Gmail account for Gmail connector
    gmail_token = None
    if gmail_accounts:
        gmail_token = get_access_token(gmail_accounts[0])
        if not gmail_token:
            print(f"Failed to get Gmail access token for {gmail_accounts[0]}")

    # Get access token from first Calendar account for Calendar connector
    calendar_token = None
    if calendar_accounts:
        calendar_token = get_access_token(calendar_accounts[0])
        if not calendar_token:
            print(
                f"Failed to get Calendar access token for {calendar_accounts[0]}")

    # Need at least one connector to work
    if not gmail_token and not calendar_token:
        print("No valid OAuth tokens available for connectors")
        return None

    # Calculate time window
    twelve_hours_ago = now - dt.timedelta(hours=12)
    twenty_four_hours_ahead = now + dt.timedelta(hours=24)

    # Determine if weekday or weekend
    is_weekend = now.weekday() >= 5  # Saturday=5, Sunday=6
    day_type = "weekend" if is_weekend else "weekday"

    # Build comprehensive system prompt
    system = """You are a focused daily-planning assistant for a clinical cardiologist who also participates in bug bounty hunting.

PERSONA & CONSTRAINTS:
- Profession: Clinical cardiologist + active bug bounty hunter
- Weekdays: Wake 06:00, out 06:40, at work 07:00, leave 15:30
  - Between patients, total hacking time ~2-3 hours in short blocks
- Weekends: Home with wife and kids
  - Total hacking time ~2-3 hours in short blocks  
- Hacking includes: Working targets, learning techniques, coding tools

YOUR TASK:
1. Use the Gmail connector to fetch emails from the last 12 hours
2. Use the Google Calendar connector to fetch events from 12h ago to 24h ahead
3. Analyze the data and produce a comprehensive, actionable daily Game Plan
4. Output ONLY valid HTML (no markdown, no code blocks)

OUTPUT FORMAT (HTML):
Create a beautifully formatted HTML document with these sections:

<html>
<head>
    <meta charset="UTF-8">
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif; max-width: 900px; margin: 40px auto; padding: 20px; background: #f5f5f5; }
        .container { background: white; padding: 40px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }
        h1 { color: #1a73e8; border-bottom: 3px solid #1a73e8; padding-bottom: 10px; }
        h2 { color: #34a853; margin-top: 30px; border-left: 4px solid #34a853; padding-left: 15px; }
        .priority { background: #fff3cd; padding: 10px; margin: 10px 0; border-radius: 4px; border-left: 4px solid #ffc107; }
        .time-slot { background: #e8f5e9; padding: 10px; margin: 10px 0; border-radius: 4px; }
        .email-item { background: #f8f9fa; padding: 10px; margin: 10px 0; border-radius: 4px; }
        .link { color: #1a73e8; text-decoration: none; }
        .link:hover { text-decoration: underline; }
        .note { font-style: italic; color: #666; }
    </style>
</head>
<body>
    <div class="container">
        <h1>Daily Game Plan - [Date]</h1>
        
        <h2>📅 Today at a Glance</h2>
        <p>[Timeline summary with key events and available windows]</p>
        
        <h2>🎯 Top Priorities</h2>
        <div class="priority">1. [Priority item with context]</div>
        <div class="priority">2. [Priority item with context]</div>
        <div class="priority">3. [Priority item with context]</div>
        
        <h2>⚡ Hacking Windows</h2>
        <div class="time-slot"><strong>[Time]:</strong> [Focus recommendation]</div>
        
        <h2>📧 Inbox Highlights</h2>
        <div class="email-item">
            <strong>[Topic/Sender]:</strong> [Summary]<br>
            <a href="[url]" class="link">[Link text]</a>
        </div>
        
        <h2>📆 Calendar Notes</h2>
        <ul>
            <li>[Prep notes, travel time, materials needed]</li>
        </ul>
        
        <h2>📚 Learning Queue</h2>
        <ul>
            <li><a href="[url]" class="link">[Article/tutorial title]</a> - [1-line context]</li>
        </ul>
        
        <h2>❤️ Health & Family</h2>
        <p>[Balance reminders, self-care, family time]</p>
    </div>
</body>
</html>

IMPORTANT RULES:
- Keep tone friendly and concise
- Respect time constraints (limited hacking windows)
- On weekends, bias toward lightweight learning over intensive hacking
- Extract and include relevant links with context
- Strip email signatures and footer noise
- NO sensitive personal/medical identifiers
- NO speculative medical advice
- Group similar emails by topic
- Prioritize actionable items over FYI content
- Output ONLY the HTML (no explanations, no markdown code blocks)"""

    # Build tools list with available connectors
    tools = []

    if gmail_token:
        tools.append({
            "type": "mcp",
            "server_label": "gmail",
            "connector_id": "connector_gmail",
            "authorization": gmail_token,
            "require_approval": "never",
        })

    if calendar_token:
        tools.append({
            "type": "mcp",
            "server_label": "google_calendar",
            "connector_id": "connector_googlecalendar",
            "authorization": calendar_token,
            "require_approval": "never",
        })

    if not tools:
        print("No connectors available")
        return None

    # Build input prompt with current context
    gmail_accounts_str = ", ".join(gmail_accounts) if gmail_accounts else "N/A"
    calendar_accounts_str = ", ".join(
        calendar_accounts) if calendar_accounts else "N/A"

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
