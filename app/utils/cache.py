from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional
from datetime import datetime, timedelta, timezone


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def load_json(path: str | Path) -> Optional[dict]:
    p = Path(path)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def save_json(path: str | Path, data: dict) -> bool:
    p = Path(path)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data))
        return True
    except Exception:
        return False


def is_fresh(ts_iso: str, ttl_hours: int) -> bool:
    try:
        ts = datetime.fromisoformat(ts_iso)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - ts < timedelta(hours=ttl_hours)
    except Exception:
        return False

