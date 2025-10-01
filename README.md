# Email + Calendar Game Plan 📧📆

AI-powered daily planning assistant that generates personalized "Game Plans" by analyzing your Gmail and Google Calendar data using OpenAI's GPT-5 with native connectors.

**Built for:** Clinical cardiologist + bug bounty hunter with limited time windows  
**Output:** Beautiful HTML/PDF daily plan with priorities, hacking windows, inbox highlights, and more

## 🚀 Quick Start (GPT-5 with Connectors)

### 1. Prerequisites

- Python 3.11+
- OpenAI account with GPT-5 access
- Gmail and Google Calendar accounts

### 2. Install Dependencies

```bash
# Create and activate virtual environment
python -m venv .venv && source .venv/bin/activate

# Upgrade pip and install packages
pip install -U pip wheel
pip install -r requirements.txt
```

### 3. Configure Environment

```bash
# Copy example environment file
cp env.example .env

# Edit .env with your values:
# - OPENAI_API_KEY: Get from https://platform.openai.com/api-keys
# - API_TOKEN: Generate with: python -c "import secrets; print(secrets.token_urlsafe(32))"
# - GMAIL_ACCOUNT_LIST: Comma-separated Gmail addresses
# - GCAL_CALENDAR_IDS: Comma-separated calendar IDs (or "primary")
# - REPORT_RECIPIENTS: Comma-separated recipient emails for the plan
# - TIMEZONE: e.g., America/Los_Angeles
# - LLM_PROVIDER: openai_connectors (default)
# - OPENAI_MODEL: gpt-5 (default)
```

### 4. Set Up Google OAuth (One-Time Setup)

🔑 **IMPORTANT:** You must handle Google OAuth yourself - OpenAI connectors use YOUR tokens:

**Step 1: Create Google Cloud Project**

- Visit https://console.cloud.google.com/
- Create project, enable Gmail API and Google Calendar API
- Go to APIs & Services → Credentials
- Create OAuth 2.0 Client ID (Desktop app)
- Copy Client ID and Client Secret to your `.env` file

**Step 2: Run OAuth Bootstrap**

```bash
python -m scripts.google_oauth_bootstrap
```

- Opens browser for Google login
- Grants required scopes: `gmail.modify`, `calendar.events`, `userinfo.email`, `userinfo.profile`
- Saves encrypted tokens to `secrets/tokens/`
- Repeat for each Gmail account you want to monitor

**Step 3: How It Works**

- Your app stores OAuth tokens locally (encrypted)
- Passes tokens to OpenAI Responses API
- OpenAI uses your tokens to call Google APIs via connectors
- Results returned through MCP protocol

### 5. Run the Server

```bash
# Set Flask app
export FLASK_APP=app.main:app

# Start server
flask run --port 8787

# In another terminal, generate your Game Plan
curl -H "X-API-Key: $API_TOKEN" http://localhost:8787/game-plan -o plan.pdf

# Or get HTML only (faster, no PDF conversion)
curl -H "X-API-Key: $API_TOKEN" http://localhost:8787/game-plan > plan.html

### Email the Plan (PDF attachment)

- Configure recipients in `.env`:

```
REPORT_RECIPIENTS=you@example.com,other@example.com
```

- Trigger email delivery:

```
curl -H "X-API-Key: $API_TOKEN" http://localhost:8787/game-plan/email
```

- The server will:
  - Generate the HTML plan
  - Convert to PDF if WeasyPrint is available
  - Email the plan as a PDF attachment via Gmail API (falls back to HTML if PDF unavailable)
  - Respond with JSON: `{ ok, message_id, recipients, pdf }`

## 🖨️ PDF Generation (WeasyPrint)

Install system libraries, then the Python package included in `requirements.txt`.

macOS (Homebrew):

```
brew update
brew install pango cairo gdk-pixbuf libffi
source .venv/bin/activate
pip install -r requirements.txt
python -c "from weasyprint import HTML; print('ok')"
```

Ubuntu/Debian:

```
sudo apt update
sudo apt install -y libcairo2 libpango-1.0-0 libgdk-pixbuf2.0-0 libffi-dev
source .venv/bin/activate
pip install -r requirements.txt
python -c "from weasyprint import HTML; print('ok')"
```

Enable in `.env`:

```
WEASYPRINT_ENABLED=true
```

Test PDF output:

```
curl -i -H "X-API-Key: $API_TOKEN" http://localhost:8787/game-plan -o plan.pdf
```

You should see `Content-Type: application/pdf` and be able to open `plan.pdf`.
```

## 🎯 How It Works

1. **You call** the `/game-plan` endpoint with your API token
2. **Flask authenticates** the request
3. **App loads** OAuth access tokens from local storage
4. **Calls OpenAI Responses API** with GPT-5, passing:
   - Gmail connector with your OAuth token
   - Calendar connector with your OAuth token
5. **GPT-5 via connectors:**
   - Fetches your emails from the last 12 hours (using your Gmail token)
   - Fetches calendar events from 12h ago to 24h ahead (using your Calendar token)
   - Analyzes all the data with your persona context
   - Generates a structured HTML plan
6. **WeasyPrint** converts HTML to beautiful PDF
7. **You receive** your personalized daily Game Plan

## 📋 What You Get

Your Game Plan includes these sections:

- **📅 Today at a Glance** - Timeline summary
- **🎯 Top Priorities** - 3-5 key action items
- **⚡ Hacking Windows** - Optimal time slots for security research
- **📧 Inbox Highlights** - Important emails grouped by topic with links
- **📆 Calendar Notes** - Prep reminders, travel time, materials needed
- **📚 Learning Queue** - Articles and tutorials to review
- **❤️ Health & Family** - Balance reminders and self-care

## 🔧 Configuration Options

### Model Selection

```bash
# Use GPT-5 (recommended, most capable)
OPENAI_MODEL=gpt-5
OPENAI_REASONING_EFFORT=medium   # minimal | low | medium | high
OPENAI_TEXT_VERBOSITY=high       # low | medium | high

# Or use GPT-5 Mini (faster, cheaper)
OPENAI_MODEL=gpt-5-mini

# Or use GPT-5 Nano (ultra-fast, lowest cost)
OPENAI_MODEL=gpt-5-nano
```

### Output Format

```bash
# Generate PDF (default)
WEASYPRINT_ENABLED=true

# Generate HTML only (faster for testing)
WEASYPRINT_ENABLED=false
```

### Provider Selection (default: openai_local)

```bash
# OpenAI connectors (model fetches Gmail/Calendar itself)
LLM_PROVIDER=openai_connectors

# Local OpenAI (server fetches data, AI curates/filters, outputs HTML) — DEFAULT
LLM_PROVIDER=openai_local

# Template fallback (no AI, fastest)
LLM_PROVIDER=template

# Enforce AI-only (disable template fallback) — DEFAULT
AI_CURATION_ONLY=true
```

## 🔄 Fallback Mode (Template-Based, No LLM)

If you want to skip GPT-5 and use simple template rendering:

```bash
# 1. Set LLM_PROVIDER in .env
LLM_PROVIDER=template

# 2. OAuth tokens already configured (same process as primary mode)

# 3. This mode uses local Google API calls + Jinja2 templates
# Much faster but less intelligent than GPT-5
```

## 🔒 Security

- **API Token:** Strong random token protects the endpoint
- **OAuth Tokens:** Stored locally, encrypted with Fernet key
- **OpenAI Connectors:** Uses YOUR tokens to call Google APIs
- **Data Privacy:** Emails/calendar treated as sensitive PII, sent to OpenAI for analysis
- **No Logging:** Message bodies never logged locally
- **Token Refresh:** Automatic refresh of expired OAuth tokens
- **Required Scopes:**
  - `gmail.modify` - Read Gmail messages (OpenAI connector requirement)
  - `calendar.events` - Read calendar events
  - `userinfo.email`, `userinfo.profile` - Get account info

## 📚 Documentation

- **AGENTS.md** - Complete architecture, security, and contributor guide
- **env.example** - All configuration options with detailed comments
- **app/providers/llm_openai.py** - GPT-5 connector implementation

## 🧪 Testing

```bash
# Run tests
pytest -q

# Check code style
black . && isort . && flake8
```

## 💰 Cost Estimate (GPT-5)

- **GPT-5:** $1.25/1M input tokens, $10.00/1M output tokens
- **Typical daily plan:** ~5,000 input tokens, ~2,000 output tokens
- **Cost per plan:** ~$0.026 per generation
- **Monthly (30 days):** ~$0.78/month

Use `gpt-5-mini` or `gpt-5-nano` for lower costs.

## 🚦 Status

✅ **Ready for production use** with GPT-5 connectors  
✅ Comprehensive error handling and fallbacks  
✅ Beautiful PDF output via WeasyPrint  
✅ Secure API authentication  
🚧 Tests and CI pipeline (in progress)

## 📝 License

Private project - see owner for details.

---

**Questions?** See AGENTS.md for detailed architecture and implementation notes.

## 🍽️ Enrichment (Hacking Lesson + Miami Eats)

Optional features enrich the daily plan when using the local/template path:

- Hacking Lesson: Fetches one article from email links, extracts a readable summary (readability-lxml), and promotes it as “Today’s Hacking Lesson”.
- Learning Queue: Builds a short queue (up to 5) from links found in your inbox.
- Miami Eats: Suggests 2–3 restaurants in Miami via Yelp Fusion API (if `YELP_API_KEY` is set), or falls back to a small static list.
- Newsletter Highlights: Extracts 2–3 top links from the preferred newsletter (Disclosed or Critical Thinking) and lists them for quick reading.

Enable in `.env`:

```
ENABLE_WEB_ENRICHMENT=true
YELP_API_KEY=<optional>
NEWSLETTER_SENDERS=drop@disclosed.news,critical-thinking@mail.beehiiv.com
ENABLE_ENRICHMENT_CACHE=true
ENRICHMENT_TTL_HOURS=24
```

Notes:
- If enrichment fails or no links are found, sections still render with a helpful message.
- For stricter privacy, keep enrichment off; the app won’t fetch article contents.
 - Newsletter preference: If available, the app prefers the latest email from Disclosed (`drop@disclosed.news`) or Critical Thinking (`critical-thinking@mail.beehiiv.com`) as the “Today’s Hacking Lesson”.
- Caching: Newsletter summaries and highlights are cached on disk for 24h (`secrets/cache/`) to avoid repeated parsing.

## 🧠 AI Curation vs Template

- `openai_connectors`: The model uses built-in connectors to fetch your data and writes the full HTML plan. Best if your API key supports connectors.
- `openai_local`: The server fetches Gmail/Calendar locally, sends a condensed JSON bundle to OpenAI, and the model produces the final HTML. This “filters everything through AI”, even without connectors.
- `template`: Fastest path that renders locally and doesn’t use AI.
