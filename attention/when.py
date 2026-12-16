"""Deterministic time phrases for reminders. Returns (due_datetime, remaining_text) or None."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

_UNIT = {"minute": 1, "min": 1, "hour": 60, "hr": 60, "day": 1440}
_REL = re.compile(r"\bin\s+(\d{1,3})\s*(minutes?|mins?|hours?|hrs?|days?)\b", re.I)
_ABS = re.compile(r"\b(tomorrow\s+)?at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", re.I)
MAX_AHEAD = timedelta(days=365)


def parse_when(text: str, now: datetime) -> tuple[datetime, str] | None:
    m = _REL.search(text)
    if m:
        n = int(m.group(1))
        mins = n * _UNIT[m.group(2).lower().rstrip("s")]
        due, span = now + timedelta(minutes=mins), m.span()
        if n < 1:
            return None
    else:
        m = _ABS.search(text)
        if not m:
            return None
        h, mi, ap = int(m.group(2)), int(m.group(3) or 0), (m.group(4) or "").lower()
        if ap:
            if not 1 <= h <= 12:
                return None
            h = h % 12 + (12 if ap == "pm" else 0)
        if h > 23 or mi > 59:
            return None
        due = now.replace(hour=h, minute=mi, second=0, microsecond=0)
        if m.group(1):
            due += timedelta(days=1)
        elif due <= now:
            due += timedelta(days=1)
        span = m.span()
    if due - now > MAX_AHEAD:
        return None
    rest = (text[:span[0]] + " " + text[span[1]:]).strip(" ,.")
    rest = re.sub(r"\s{2,}", " ", rest)
    rest = re.sub(r"^(to|that)\s+", "", rest, flags=re.I).strip(" ,.")
    return (due, rest) if rest else None
