# Corrected Implementation - OpenAI Connectors with GPT-5

**Date:** September 30, 2025  
**Status:** ✅ Corrected and ready for use

## 🔴 CRITICAL CORRECTION

The initial implementation was **based on a misunderstanding** of OpenAI connectors. Here's what was wrong and what's correct:

### ❌ What I Got WRONG Initially

1. **OAuth Management:**

   - **WRONG:** "OpenAI connectors handle authentication for you"
   - **WRONG:** "No local OAuth tokens needed"
   - **WRONG:** "Authorize connectors in OpenAI platform settings"

2. **API Usage:**
   - **WRONG:** Used `client.chat.completions.create()`
   - **WRONG:** No `tools` parameter
   - **WRONG:** No explicit connector configuration

### ✅ What is CORRECT

1. **OAuth Management:**

   - YOUR application must handle Google OAuth
   - OAuth tokens stored locally (encrypted)
   - Run `python -m scripts.google_oauth_bootstrap` to obtain tokens
   - Required scopes: `gmail.modify`, `calendar.events`, `userinfo.email`, `userinfo.profile`

2. **API Usage:**
   - Use `client.responses.create()` (Responses API, not Chat Completions)
   - Pass `tools` parameter with connector configurations
   - Each connector needs `authorization` field with OAuth access token
   - Connectors are MCP tools with `connector_id` instead of `server_url`

## 📋 Correct Implementation Summary

### Architecture Flow

```
1. User calls /game-plan endpoint
2. Flask authenticates request
3. App loads OAuth tokens from secrets/tokens/
4. App refreshes expired tokens if needed
5. App calls OpenAI Responses API:
   client.responses.create(
     model="gpt-5",
     tools=[
       {
         "type": "mcp",
         "connector_id": "connector_gmail",
         "authorization": "<your-gmail-oauth-token>",
         ...
       },
       {
         "type": "mcp",
         "connector_id": "connector_googlecalendar",
         "authorization": "<your-calendar-oauth-token>",
         ...
       }
     ],
     input="<prompt>"
   )
6. GPT-5 uses connectors to call Google APIs (using YOUR tokens)
7. GPT-5 analyzes data and generates HTML
8. App converts HTML to PDF
9. Returns PDF to user
```

### Key Files Updated

1. **`app/google/services.py`**

   - Added `CONNECTOR_SCOPES` constant
   - Added `get_access_token()` function to fetch/refresh tokens

2. **`app/providers/llm_openai.py`**

   - Renamed function to `generate_plan_via_openai_connectors()`
   - Now takes `gmail_accounts` and `calendar_accounts` parameters
   - Loads OAuth tokens using `get_access_token()`
   - Uses `client.responses.create()` API
   - Builds `tools` list with connectors
   - Passes OAuth tokens in `authorization` field
   - Extracts result from `response.output_text`

3. **`app/main.py`**

   - Updated to pass account lists to connector function
   - Added comment explaining OAuth token usage

4. **`scripts/google_oauth_bootstrap.py`**
   - Updated scopes to `gmail.modify` and `calendar.events`
   - Added comments referencing OpenAI docs

### Connector Configuration

```python
# Example connector configuration
{
    "type": "mcp",
    "server_label": "gmail",
    "connector_id": "connector_gmail",
    "authorization": "ya29.A0AS3H6...",  # OAuth access token
    "require_approval": "never",
}
```

### Available Connectors

| Connector ID               | Purpose              | Required Scopes                                         |
| -------------------------- | -------------------- | ------------------------------------------------------- |
| `connector_gmail`          | Read Gmail emails    | `gmail.modify`, `userinfo.email`, `userinfo.profile`    |
| `connector_googlecalendar` | Read calendar events | `calendar.events`, `userinfo.email`, `userinfo.profile` |

## 🔧 Setup Steps (CORRECTED)

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Create Google Cloud Project

- Visit https://console.cloud.google.com/
- Create project
- Enable Gmail API and Google Calendar API
- Create OAuth 2.0 Client ID (Desktop app)
- Note Client ID and Client Secret

### 3. Configure Environment

```bash
cp env.example .env
# Edit .env:
OPENAI_API_KEY=sk-proj-...
GOOGLE_OAUTH_CLIENT_ID=your-id.apps.googleusercontent.com
GOOGLE_OAUTH_CLIENT_SECRET=your-secret
GMAIL_ACCOUNT_LIST=your.email@gmail.com
GCAL_CALENDAR_IDS=primary
LLM_PROVIDER=openai_connectors
```

### 4. Obtain OAuth Tokens (REQUIRED!)

```bash
python -m scripts.google_oauth_bootstrap
```

- Opens browser for Google login
- Grants scopes: `gmail.modify`, `calendar.events`, `userinfo.email`, `userinfo.profile`
- Saves tokens to `secrets/tokens/your.email@gmail.com.json`
- Repeat for each Gmail account

### 5. Run Application

```bash
export FLASK_APP=app.main:app
flask run --port 8787

# In another terminal:
curl -H "X-API-Key: $API_TOKEN" http://localhost:8787/game-plan -o plan.pdf
```

## 🔐 Security Notes

### OAuth Token Security

- Tokens stored locally in `secrets/tokens/`
- Encrypted with Fernet key (`OAUTH_STORE_KEY`)
- Automatically refreshed when expired
- Contain `gmail.modify` scope (read access, despite name)

### Data Privacy

- Email and calendar data sent to OpenAI for analysis
- OpenAI uses YOUR OAuth tokens to call Google APIs
- OpenAI can see your email/calendar content during generation
- Consider using a dedicated Gmail account for this app

### Token Scopes Explained

- `gmail.modify`: Required by OpenAI Gmail connector (grants read access)
- `calendar.events`: Read calendar events
- `userinfo.email`: Get user's email address
- `userinfo.profile`: Get user profile information

## 📖 References

- **OpenAI Connectors Documentation:** https://platform.openai.com/docs/guides/tools-connectors-mcp
- **Responses API Documentation:** https://platform.openai.com/docs/api-reference/responses
- **OAuth 2.0 Playground (for testing):** https://developers.google.com/oauthplayground

## ✅ Verification Checklist

Before using the app, verify:

- [ ] Google Cloud project created
- [ ] Gmail API enabled
- [ ] Google Calendar API enabled
- [ ] OAuth 2.0 Client ID created (Desktop app)
- [ ] Client ID and Secret in `.env`
- [ ] OPENAI_API_KEY in `.env`
- [ ] `python -m scripts.google_oauth_bootstrap` run successfully
- [ ] Tokens exist in `secrets/tokens/` directory
- [ ] Flask server starts without errors
- [ ] `/game-plan` endpoint returns HTML/PDF

## 🎯 What Connectors Actually Do

**They delegate Google API calls to OpenAI, NOT authentication.**

### Without Connectors (Old Way)

```
Your App → Load OAuth Token → Your App Calls Gmail API → Process Results →
Your App Calls Calendar API → Process Results → Format Data → Send to LLM
```

### With Connectors (New Way)

```
Your App → Load OAuth Token → Pass to OpenAI → OpenAI Calls Gmail API →
OpenAI Calls Calendar API → GPT-5 Processes & Generates Output
```

**The benefit:** GPT-5 decides what data to fetch and directly processes it, producing richer output.

**The requirement:** You still manage OAuth tokens, but delegate API execution to OpenAI.

## 🔄 Migration from Initial (Incorrect) Implementation

If you followed my initial incorrect instructions:

1. **DO NOT** try to authorize connectors in OpenAI platform UI (that's for ChatGPT, not API)
2. **DO** set up Google Cloud OAuth as described above
3. **DO** run the OAuth bootstrap script
4. **DO** update to the corrected code (already done in this implementation)

The corrected code is backward compatible with existing OAuth tokens, but you may need to re-authorize if your tokens don't have the required scopes (`gmail.modify` and `calendar.events`).

---

**Apologies for the confusion in the initial implementation. The corrected version follows OpenAI's actual connector API specification.**
