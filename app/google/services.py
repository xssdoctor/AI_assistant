from __future__ import annotations

import os
from typing import Optional, Any

from .creds import load_token, save_token


DEFAULT_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
]

# Scopes required for OpenAI Connectors
CONNECTOR_SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",  # Required for Gmail connector
    # Required for Calendar connector
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/userinfo.email",  # Required for profile
    "https://www.googleapis.com/auth/userinfo.profile",  # Required for profile
]


def get_gmail_service(email: str) -> Optional[Any]:
    creds = load_token(email)
    if not creds:
        return None
    try:
        from googleapiclient.discovery import build  # type: ignore

        return build("gmail", "v1", credentials=creds, cache_discovery=False)
    except Exception:
        return None


def get_calendar_service(email: str) -> Optional[Any]:
    creds = load_token(email)
    if not creds:
        return None
    try:
        from googleapiclient.discovery import build  # type: ignore

        return build("calendar", "v3", credentials=creds, cache_discovery=False)
    except Exception:
        return None


def get_access_token(email: str) -> Optional[str]:
    """Return a fresh OAuth access token for the given account, refreshing if needed."""
    creds = load_token(email)
    if not creds:
        return None
    try:
        if hasattr(creds, "expired") and creds.expired and getattr(creds, "refresh_token", None):
            from google.auth.transport.requests import Request  # type: ignore

            creds.refresh(Request())
            try:
                save_token(email, creds)
            except Exception:
                pass
        return getattr(creds, "token", None)
    except Exception:
        return None


def get_access_token(email: str) -> Optional[str]:
    """Get a fresh OAuth access token for the given email account.

    This token is used for OpenAI connectors authentication.
    Returns None if credentials not found or refresh fails.
    """
    creds = load_token(email)
    if not creds:
        return None

    try:
        # Refresh the token if expired
        if creds.expired and creds.refresh_token:
            from google.auth.transport.requests import Request  # type: ignore
            creds.refresh(Request())
            # Save the refreshed credentials
            from .creds import save_token
            save_token(email, creds)

        return creds.token
    except Exception as e:
        print(f"Failed to get access token for {email}: {e}")
        return None
