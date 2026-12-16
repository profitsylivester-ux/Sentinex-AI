"""Markdown checklist parser: `- [ ] text due:YYYY-MM-DD`."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

_LINE = re.compile(r"^\s*[-*]\s+\[( |x|X)\]\s+(.*\S)\s*$")
_DUE = re.compile(r"\bdue:(\d{4}-\d{2}-\d{2})\b")


@dataclass(frozen=True)
class Task:
    text: str
    done: bool
    due: date | None = None


def parse_tasks(text: str) -> list[Task]:
    out = []
    for line in text.splitlines():
        m = _LINE.match(line)
        if not m:
            continue
        body, due = m.group(2), None
        d = _DUE.search(body)
        if d:
            try:
                due = date.fromisoformat(d.group(1))
            except ValueError:
                due = None
            body = _DUE.sub("", body).strip()
        out.append(Task(body[:200], m.group(1) != " ", due))
    return out[:500]
