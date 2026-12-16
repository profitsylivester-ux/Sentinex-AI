"""Minimal read-only .ics parser (standard library only)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

MAX_EVENTS = 5000


@dataclass(frozen=True)
class Event:
    summary: str
    start: datetime
    end: datetime
    all_day: bool = False
    repeats_unexpanded: bool = False


def _unfold(text: str) -> list[str]:
    out: list[str] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line[:1] in (" ", "\t") and out:
            out[-1] += line[1:]
        else:
            out.append(line)
    return out


def _unescape(s: str) -> str:
    return re.sub(r"\\([nN,;\\])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), s)


def _dt(value: str, params: str) -> tuple[datetime, bool] | None:
    v = value.strip()
    try:
        if "VALUE=DATE" in params.upper() or re.fullmatch(r"\d{8}", v):
            return datetime.strptime(v[:8], "%Y%m%d"), True
        return datetime.strptime(v.rstrip("Z")[:15], "%Y%m%dT%H%M%S"), False  # times treated as local
    except ValueError:
        return None


def _add_month(d: datetime, n: int) -> datetime | None:
    m = d.month - 1 + n
    try:
        return d.replace(year=d.year + m // 12, month=m % 12 + 1)
    except ValueError:
        return None


def _occurrences(start: datetime, rule: dict[str, str], lo: datetime, hi: datetime):
    freq, step = rule.get("FREQ", ""), max(1, int(rule.get("INTERVAL", "1") or 1))
    if freq not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY") or "BYDAY" in rule or "BYMONTHDAY" in rule:
        return None
    count = int(rule["COUNT"]) if rule.get("COUNT", "").isdigit() else None
    until = None
    if "UNTIL" in rule:
        u = _dt(rule["UNTIL"], "")
        until = u[0] + timedelta(days=1) if u else None
    out, i = [], 0
    while i < 3000:
        if freq == "DAILY": cur = start + timedelta(days=i * step)
        elif freq == "WEEKLY": cur = start + timedelta(weeks=i * step)
        elif freq == "MONTHLY": cur = _add_month(start, i * step)
        else: cur = _add_month(start, 12 * i * step)
        i += 1
        if cur is None: continue
        if (count is not None and i > count) or cur >= hi or (until and cur >= until):
            break
        out.append(cur)
    return out


def parse_events(text: str, lo: datetime, hi: datetime) -> list[Event]:
    """Events overlapping [lo, hi), sorted by start."""
    events: list[Event] = []
    cur: dict | None = None
    for line in _unfold(text):
        if line.upper() == "BEGIN:VEVENT":
            cur = {}
        elif line.upper() == "END:VEVENT" and cur is not None:
            _finish(cur, lo, hi, events)
            cur = None
        elif cur is not None and ":" in line:
            head, _, val = line.partition(":")
            name, _, params = head.partition(";")
            cur.setdefault(name.upper(), (params, val))
        if len(events) >= MAX_EVENTS:
            break
    return sorted(events, key=lambda e: e.start)


def _finish(c: dict, lo: datetime, hi: datetime, events: list[Event]) -> None:
    if "DTSTART" not in c:
        return
    s = _dt(c["DTSTART"][1], c["DTSTART"][0])
    if not s:
        return
    start, all_day = s
    e = _dt(c["DTEND"][1], c["DTEND"][0]) if "DTEND" in c else None
    dur = (e[0] - start) if e and e[0] > start else (timedelta(days=1) if all_day else timedelta())
    summary = _unescape(c.get("SUMMARY", ("", "(no title)"))[1]).strip()[:200] or "(no title)"
    rule = {}
    if "RRULE" in c:
        rule = dict(p.split("=", 1) for p in c["RRULE"][1].split(";") if "=" in p)
    starts, unexpanded = [start], False
    if rule:
        occ = _occurrences(start, rule, lo, hi)
        if occ is None:
            unexpanded = True
        else:
            starts = occ
    for st in starts:
        if st < hi and st + dur > lo or (dur == timedelta() and lo <= st < hi):
            events.append(Event(summary, st, st + dur, all_day, unexpanded))
