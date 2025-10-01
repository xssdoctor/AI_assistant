import os
from typing import Optional
from flask import abort, request


def _get_token_from_headers() -> Optional[str]:
    # Prefer X-API-Key, then Bearer token
    api_key = request.headers.get("X-API-Key")
    if api_key:
        return api_key
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth.split(" ", 1)[1].strip()
    return None


def require_api_key() -> None:
    expected = os.getenv("API_TOKEN", "")
    provided = _get_token_from_headers()
    if not expected or not provided or provided != expected:
        abort(401)
