from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Optional


TOKENS_DIR = Path(os.getenv("GOOGLE_TOKENS_DIR", "secrets/tokens"))
TOKENS_DIR.mkdir(parents=True, exist_ok=True)


def _fernet() -> Optional["Fernet"]:
    key = os.getenv("OAUTH_STORE_KEY")
    if not key:
        return None
    try:
        from cryptography.fernet import Fernet  # type: ignore

        # Allow raw key or urlsafe base64 key
        if len(key) != 44:
            # assume raw bytes in base64
            key = base64.urlsafe_b64encode(key.encode()).decode()
        return Fernet(key)
    except Exception:
        return None


def _token_path(email: str) -> Path:
    safe = email.replace("/", "_")
    return TOKENS_DIR / f"{safe}.json"


def save_token(email: str, creds) -> None:
    data = {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": creds.scopes,
    }
    raw = json.dumps(data).encode()
    f = _fernet()
    blob = f.encrypt(raw) if f else raw
    _token_path(email).write_bytes(blob)


def load_token(email: str):
    p = _token_path(email)
    if not p.exists():
        return None
    blob = p.read_bytes()
    f = _fernet()
    raw = f.decrypt(blob) if f else blob
    data = json.loads(raw.decode())
    try:
        from google.oauth2.credentials import Credentials  # type: ignore

        return Credentials(
            token=data.get("token"),
            refresh_token=data.get("refresh_token"),
            token_uri=data.get("token_uri"),
            client_id=data.get("client_id"),
            client_secret=data.get("client_secret"),
            scopes=data.get("scopes"),
        )
    except Exception:
        return None
