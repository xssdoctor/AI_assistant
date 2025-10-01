#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Ensure project root on sys.path before importing app modules
ROOT = str(Path(__file__).parent.parent)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from dotenv import load_dotenv
from googleapiclient.discovery import build
from google_auth_oauthlib.flow import InstalledAppFlow
from app.google.creds import save_token


def main():
    # Load .env for GOOGLE_* variables if present
    load_dotenv()
    client_id = os.getenv("GOOGLE_OAUTH_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise SystemExit(
            "Set GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET in environment.")

    # Scopes required for OpenAI Connectors
    # See: https://platform.openai.com/docs/guides/tools-connectors-mcp
    scopes = [
        # Gmail scopes (read + send)
        "https://www.googleapis.com/auth/gmail.modify",
        "https://www.googleapis.com/auth/gmail.send",
        # Calendar read scope
        "https://www.googleapis.com/auth/calendar.events.readonly",
        # Profile scopes
        "https://www.googleapis.com/auth/userinfo.email",
        "https://www.googleapis.com/auth/userinfo.profile",
        "openid",
    ]

    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }
    }

    flow = InstalledAppFlow.from_client_config(client_config, scopes=scopes)
    creds = flow.run_local_server(
        open_browser=True, prompt="consent", port=8765)

    # Identify the account email
    try:
        oauth2 = build("oauth2", "v2", credentials=creds)
        userinfo = oauth2.userinfo().get().execute()
        email = userinfo.get("email")
    except Exception:
        email = None

    if not email:
        print("Could not determine email via userinfo; please input manually.")
        email = input("Email address for this token: ").strip()

    save_token(email, creds)
    print(f"Saved token for {email}.")


if __name__ == "__main__":
    main()
