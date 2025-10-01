from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo


def now_tz(tz_name: str) -> dt.datetime:
    tz = ZoneInfo(tz_name)
    return dt.datetime.now(tz)


def window_for_plan(now: dt.datetime) -> tuple[dt.datetime, dt.datetime]:
    # Emails last 12 hours; events from now-12h to now+24h
    start = now - dt.timedelta(hours=12)
    end = now + dt.timedelta(hours=24)
    return start, end


def fmt_date(d: dt.datetime) -> str:
    return d.strftime("%A, %B %d, %Y")

