# AGENTS Guide

This file directs human and AI contributors working in this repository. It defines scope, architecture, conventions, security practices, and concrete steps to build, test, and iterate on the app.

## Identity & Purpose

- Build a Python app that connects to an LLM and my Gmail + Google Calendar accounts.
- Produce a daily "Game Plan" by reading incoming email and calendar events and summarizing them into actionable guidance for the day.
- Incorporate my personal context, interests, and schedule constraints so the plan is realistic and useful.

## Persona & Context

- Profession: Clinical cardiologist and active bug bounty hunter.
- Weekdays: Wake 06:00, out 06:40, at work 07:00, leave 15:30. Between patients, total hacking time ~2–3 hours in short blocks.
- Weekends: Home with wife and kids; total hacking time ~2–3 hours in short blocks.
- Hacking includes: Working targets, learning techniques, coding tools.

## High-Level Architecture

- Flask API with a single authenticated endpoint that triggers generation of the Game Plan.
- Data sources:
  - Gmail: Multiple accounts. Fetch emails from the last 12 hours via OpenAI connectors.
  - Google Calendar: Multiple calendars. Fetch events from [now - 12h, now + 24h] window via OpenAI connectors.
- Processing pipeline (GPT-5 with Connectors - Primary Path):
  1. Authenticate API request with pre-shared token
  2. Load OAuth access tokens from local storage (for Gmail and Calendar)
  3. Call GPT-5 Responses API with connectors, passing OAuth tokens
  4. GPT-5 uses connectors to fetch email + calendar data via OpenAI's API layer
  5. GPT-5 analyzes data with persona context and generates structured HTML plan
  6. Convert HTML to PDF via WeasyPrint (optional)
  7. Return PDF or HTML to client
- Fallback pipeline (Local Google API - Legacy):
  1. Fetch and normalize email + event data via local Google OAuth
  2. Extract links and key entities, cluster by topic
  3. Build structured prompt with persona + constraints
  4. Render via Jinja2 template
  5. Convert to PDF
- Output:
  - A downloadable HTML/PDF daily Game Plan with links and clear action items, recommendations for hacking windows, and focus topics.

## API Contract

- Endpoint: `GET /game-plan`
- Auth: Pre-shared token in header `X-API-Key: $API_TOKEN` or Bearer token. Reject missing/invalid.
- Behavior: Trigger full pipeline; return JSON with status, plus signed URL or inline PDF/HTML.
- Idempotency: Safe to call multiple times; cache inputs during the 12h window to avoid duplicates.

## Environment & Secrets

- Required environment variables (All Modes):
  - `OPENAI_API_KEY` - Your OpenAI API key with GPT-5 access
  - `OPENAI_MODEL` - Model to use (default: `gpt-5`, alternatives: `gpt-5-mini`, `gpt-5-nano`)
  - `LLM_PROVIDER` - Set to `openai_connectors` (default) or `template` (fallback)
  - `API_TOKEN` - Pre-shared token for endpoint authentication
  - `GMAIL_ACCOUNT_LIST` - Comma-separated emails to fetch from
  - `GCAL_CALENDAR_IDS` - Comma-separated calendar IDs (or "primary")
  - `TIMEZONE` - e.g., `America/Los_Angeles`
  - `WEASYPRINT_ENABLED` - `true` (default) or `false` to skip PDF generation
- Required for OAuth (Both Primary and Fallback Modes):
  - `GOOGLE_PROJECT_ID`
  - `GOOGLE_OAUTH_CLIENT_ID` - From Google Cloud Console
  - `GOOGLE_OAUTH_CLIENT_SECRET` - From Google Cloud Console
  - `GOOGLE_REDIRECT_URI` - For OAuth flow (e.g., `http://localhost:8765`)
  - `OAUTH_STORE_KEY` - Fernet encryption key for stored OAuth tokens
- Secrets handling:
  - Never commit secrets. Use `.env` (git-ignored) locally and secret managers in production.
  - **OAuth tokens required for both modes:** Run `python scripts/google_oauth_bootstrap.py` to obtain tokens
  - Connectors use your OAuth tokens but OpenAI handles the Google API calls
  - Store OAuth refresh tokens encrypted at rest. Rotate on schedule.
  - Rotate API_TOKEN and OPENAI_API_KEY regularly.

## Data Privacy & Safety

- Treat emails and calendar events as sensitive PII.
- Avoid sending raw data to the LLM. Summarize and minimize where possible.
- Strip signatures and footers when feasible. Redact obvious PII not needed for planning.
- Log only high-level metrics and anonymized counts; never log message bodies.
- If emails possibly contain PHI, avoid including medical identifiers in prompts or outputs.

## Tech Choices

- Runtime: Python 3.11+
- Web: Flask
- LLM: OpenAI GPT-5 with Gmail and Google Calendar connectors
  - API: `openai>=1.40.0` with Responses API connector support
  - Model: `gpt-5` (recommended), `gpt-5-mini`, or `gpt-5-nano`
  - Pricing (as of 2025): GPT-5 input $1.25/1M tokens, output $10.00/1M tokens
- Google OAuth: `google-api-python-client`, `google-auth`, `google-auth-oauthlib` (required for all modes)
  - Connectors use YOUR OAuth tokens, OpenAI handles Google API calls
  - Required scopes: `gmail.modify`, `calendar.events`, `userinfo.email`, `userinfo.profile`
- HTML -> PDF: `WeasyPrint` (62.0+) for quality rendering
- Task scheduling: Optional `APScheduler` for periodic runs; initial MVP is on-demand via the endpoint
- Formatting & Lint: `black`, `isort`, `flake8` (or `ruff`)
- Testing: `pytest`

## Repository Structure (proposed)

- `app/`
  - `main.py` (Flask app / endpoint)
  - `auth.py` (API-key auth)
  - `providers/`
    - `gmail.py` (fetch/normalize messages)
    - `calendar.py` (fetch/normalize events)
    - `llm.py` (prompt assembly + LLM calls)
  - `render/`
    - `templates/` (Jinja2 templates)
    - `pdf.py` (HTML -> PDF)
  - `utils/` (timezones, dedupe, link extraction)
- `tests/` (unit + integration with recorded fixtures)
- `AGENTS.md` (this file)
- `README.md` (quick start)
- `.env.example` (vars, no secrets)

## Output Specification (Game Plan)

The plan should be deterministic in structure and friendly in tone:

- Sections:
  - Today at a Glance (timeline summary)
  - Top Priorities (3–5 items)
  - Hacking Windows (time slots + focus recommendations)
  - Inbox Highlights (grouped by topic; each with links)
  - Calendar Notes (prep, travel buffers, materials)
  - Learning Queue (articles/tutorials from emails)
  - Health & Family (weekend-aware, reminders, balance)
- Constraints-aware:
  - Respect weekday schedule and limited windows.
  - On weekends, bias suggestions to lightweight learning or planning.
- Links: Include extracted links with 1-line context. Prefer domain and short titles.
- Safety: No speculative medical advice; no sensitive patient details.

## Prompting Strategy (GPT-5 with Connectors)

- System prompt captures persona, constraints, and desired output format as HTML
- Comprehensive prompt includes:
  - Persona details: Clinical cardiologist + bug bounty hunter
  - Time constraints: Weekday/weekend schedules, limited hacking windows
  - Output structure: HTML template with specific sections (Today at a Glance, Top Priorities, Hacking Windows, etc.)
  - Security rules: No sensitive identifiers, no medical advice
  - Styling: Embedded CSS for professional appearance
- User prompt provides:
  - Current date/time and timezone
  - Day type (weekday vs weekend)
  - Time window for data fetching (12h ago to 24h ahead)
  - Configured Gmail accounts and calendar IDs
  - Explicit instruction to use Gmail and Google Calendar connectors
- GPT-5 autonomously:
  - Fetches email data via Gmail connector (last 12 hours)
  - Fetches calendar events via Google Calendar connector (36h window)
  - Analyzes and clusters information by topic
  - Extracts actionable items and relevant links
  - Generates complete HTML document matching the template
- Token budgeting:
  - Max output: 8000 tokens for comprehensive plan
  - Temperature: 0.2 for consistency
  - Model handles prioritization and summarization autonomously
- Fallbacks:
  - If GPT-5 fails, falls back to local Google API fetch + Jinja2 template rendering
  - If PDF generation fails, returns HTML directly

## Implementation Plan (MVP)

1. ✅ Bootstrap Flask with `GET /game-plan` and header auth
2. ✅ Implement GPT-5 integration with OpenAI connectors
3. ✅ Configure comprehensive system prompt with persona + constraints
4. ✅ Implement LLM call with retries, timeouts, and error handling
5. ✅ Add HTML cleanup and validation for LLM output
6. ✅ Render HTML to PDF via WeasyPrint
7. ✅ Return PDF or HTML based on configuration
8. ✅ Add fallback path with local Google OAuth (legacy support)
9. Add unit tests for prompt assembly, LLM integration, and rendering
10. Add integration tests with mocked OpenAI connector responses

### Google OAuth Setup (Required for Both Primary and Fallback Paths)

**IMPORTANT:** OpenAI connectors do NOT handle OAuth for you. Your application must manage Google OAuth tokens.

1. **Create Google Cloud Project:**
   - Visit https://console.cloud.google.com/
   - Create a new project or select existing
   - Enable Gmail API and Google Calendar API
2. **Create OAuth Credentials:**
   - Go to APIs & Services → Credentials
   - Create OAuth 2.0 Client ID (Desktop app)
   - Note the Client ID and Client Secret
3. **Configure Environment:**

   ```bash
   # In .env file
   GOOGLE_OAUTH_CLIENT_ID=your-client-id.apps.googleusercontent.com
   GOOGLE_OAUTH_CLIENT_SECRET=your-client-secret
   OPENAI_API_KEY=sk-proj-your-key-here
   OPENAI_MODEL=gpt-5
   LLM_PROVIDER=openai_connectors
   ```

4. **Obtain OAuth Tokens:**

   ```bash
   python scripts/google_oauth_bootstrap.py
   ```

   - This opens a browser for Google login
   - Grants required scopes: `gmail.modify`, `calendar.events`, `userinfo.email`, `userinfo.profile`
   - Saves encrypted tokens to `secrets/tokens/`
   - Repeat for each Gmail account

5. **How Connectors Work:**
   - Your app loads OAuth tokens from local storage
   - Passes tokens to OpenAI Responses API via `authorization` field
   - OpenAI calls Google APIs on your behalf (using your tokens)
   - Results returned through MCP tool call responses

## Local Development

- Prereqs: Python 3.11+, `pip` + `venv`, OpenAI account with GPT-5 access
- Setup:

  ```bash
  # Create and activate virtual environment
  python -m venv .venv && source .venv/bin/activate

  # Upgrade pip
  pip install -U pip wheel

  # Install dependencies
  pip install -r requirements.txt

  # Copy and configure environment
  cp env.example .env
  # Edit .env with your values:
  #   - OPENAI_API_KEY (from https://platform.openai.com/api-keys)
  #   - API_TOKEN (generate with: python -c "import secrets; print(secrets.token_urlsafe(32))")
  #   - GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET (from Google Cloud Console)
  #   - GMAIL_ACCOUNT_LIST (your Gmail addresses)
  #   - GCAL_CALENDAR_IDS (your calendar IDs, or "primary" for main calendar)
  #   - TIMEZONE (your timezone, e.g., America/Los_Angeles)

  # Obtain Google OAuth tokens (one-time setup per account)
  python scripts/google_oauth_bootstrap.py
  # This opens browser, grants scopes, saves tokens to secrets/tokens/
  # Repeat for each Gmail account you want to use
  ```

- Run:

  ```bash
  # Start Flask server
  FLASK_APP=app.main:app flask run --port 8787

  # Generate Game Plan
  curl -H "X-API-Key: $API_TOKEN" http://localhost:8787/game-plan -o plan.pdf

  # Or get HTML only (faster for testing)
  curl -H "X-API-Key: $API_TOKEN" http://localhost:8787/game-plan
  ```

- Fallback Mode (template-based, no LLM):
  ```bash
  # Set LLM_PROVIDER=template in .env
  # OAuth tokens already obtained above
  # This mode uses local Google API calls + Jinja2 templates
  ```

## Testing & Quality

- Unit tests: parsing emails, extracting links, merging events, prompt building.
- Integration tests: mocked Google + LLM responses (use recorded fixtures).
- Style: `black . && isort . && flake8`
- CI: run tests + lint; block on secrets in diff.

## Edge Cases & Reliability

- Timezones and daylight changes; always use `TIMEZONE` and zone-aware datetimes.
- Duplicate emails across accounts; dedupe via message-id/thread-id + hash of snippet.
- Retry transient API failures with exponential backoff.
- Rate limits: respect provider quotas; batch reads conservatively.
- Large messages: strip quoted text and signatures before summarization.
- Reentrancy: concurrent calls should not corrupt token store or cache.

## Security Model

- API endpoint is private: use strong random `API_TOKEN`; consider IP allowlist/reverse proxy.
- Store OAuth tokens encrypted (e.g., Fernet key from `OAUTH_STORE_KEY`).
- Minimize data retention; optionally keep only metadata post-processing.

## Roadmap

- ✅ v0: On-demand, single endpoint, PDF output with GPT-5 connectors
- v1: Scheduled run with email delivery of the plan
- v2: Interactive web view with per-item actions and deferrals
- v3: Per-topic digests and long-term learning queue management
- v4: Multi-modal support (analyze email attachments, calendar images)
- v5: Adaptive learning from user feedback and action patterns

## Contributor Guidance (Humans & AI Agents)

- Follow this AGENTS guide for architecture and safety constraints.
- Prefer small, focused changes; avoid renames unless materially beneficial.
- Never commit secrets or real user data; use fixtures.
- Write tests for non-trivial logic; keep coverage for critical paths.
- Keep prompts and output formats stable; if you change them, update templates, tests, and this doc.
- Before destructive actions, confirm intent via issues/PR description.

## Acceptance Criteria (MVP)

- Authenticated `GET /game-plan` returns a valid PDF/HTML within 30s under normal conditions.
- Pulls email from last 12h across 3 Gmail accounts and events across 2 calendars.
- Output matches the specified sections and respects persona constraints.
- No secrets in logs; errors are actionable; retries for transient failures.

## Example LLM System Prompt (Sketch)

You are a focused daily-planning assistant for a clinical cardiologist who also participates in bug bounty hunting. Respect limited weekday hacking windows (~2–3h total in short blocks) and family time on weekends. Produce a concise, actionable plan with the sections: Today at a Glance, Top Priorities, Hacking Windows, Inbox Highlights (with links), Calendar Notes, Learning Queue, Health & Family. Keep a friendly, concise tone. Avoid medical advice. Never include sensitive personal identifiers.

## Example User Payload (Summarized Inputs)

- Date/time/timezone
- Calendar skeleton: events with titles, start/end, location, travel needs
- Email digest (last 12h): per-thread subject, sender, brief snippet, extracted links, topic tag
- Known context flags: weekday/weekend, known meetings, desired focus areas

## Example Output Snippet

- Top Priorities
  - Clinic prep: Review echo results for 10:00 and 11:30 patients (15m each)
  - Bug bounty: Audit auth flows on target-X; start with session fixation cases
  - Admin: Reply to Dr. Smith re: Friday coverage (template reply OK)

This document is the source of truth. When behavior changes, update AGENTS.md.
