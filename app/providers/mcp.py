from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List


def mcp_fetch_recent_emails(accounts: list[str], since: dt.datetime) -> List[Dict[str, Any]]:
    """Placeholder for an MCP-backed Gmail fetcher.
    Implement an MCP client that connects to a Gmail MCP server and requests
    recent messages (last 12h) for each configured account.
    """
    # TODO: Implement MCP client; for now, return empty
    return []


def mcp_fetch_events(calendar_ids: list[str], start: dt.datetime, end: dt.datetime) -> List[Dict[str, Any]]:
    """Placeholder for an MCP-backed Calendar fetcher."""
    # TODO: Implement MCP client; for now, return empty
    return []

