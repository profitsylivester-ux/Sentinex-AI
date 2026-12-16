"""Read-only agenda and task tools. Files are read through PathGuard (Tool.paths)."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Callable

import yaml
from pydantic import BaseModel, Field

from core.tools import Tool
from core.types import AccessMode, Tier, ToolResult
from productivity.ics import parse_events
from productivity.tasks import parse_tasks

MAX_FILE = 2_000_000


def load_paths(cfg: str | Path) -> dict[str, str]:
    try:
        d = yaml.safe_load(Path(cfg).read_text(encoding="utf-8")) or {}
    except OSError:
        d = {}
    return {k: str(d[k]) for k in ("calendar_file", "tasks_file") if d.get(k)}


def _read(path: str) -> str | None:
    p = Path(path)
    if not p.is_file() or p.stat().st_size > MAX_FILE:
        return None
    return p.read_text(encoding="utf-8", errors="replace")


class AgendaIn(BaseModel):
    days: int = Field(default=1, ge=1, le=31)
    start_offset: int = Field(default=0, ge=0, le=365)  # 0 = today, 1 = tomorrow


class TasksIn(BaseModel):
    include_done: bool = False


class ReadAgenda(Tool):
    name, tier, InputModel = "read_agenda", Tier.READ_ONLY, AgendaIn
    description = "Show calendar events from the local calendar file."

    def __init__(self, path: str | None, now: Callable[[], datetime] = datetime.now) -> None:
        self._path, self._now = path, now

    def paths(self, inp):
        return [(self._path, AccessMode.READ)] if self._path else []

    def run(self, inp):
        if not self._path:
            return ToolResult(ok=False, error="No calendar file is set in config/productivity.yaml.")
        text = _read(self._path)
        if text is None:
            return ToolResult(ok=False, error=f"Calendar file not found or too large: {self._path}")
        lo = datetime.combine(self._now().date() + timedelta(days=inp.start_offset), time.min)
        hi = lo + timedelta(days=inp.days)
        ev = parse_events(text, lo, hi)
        return ToolResult(ok=True, data={"from": lo.date().isoformat(), "to": (hi - timedelta(days=1)).date().isoformat(),
            "events": [{"summary": e.summary, "start": e.start.isoformat(), "end": e.end.isoformat(),
                        "all_day": e.all_day, "unexpanded": e.repeats_unexpanded} for e in ev[:100]]})


class ListTasks(Tool):
    name, tier, InputModel = "list_tasks", Tier.READ_ONLY, TasksIn
    description = "Show tasks from the local task file."

    def __init__(self, path: str | None, today: Callable[[], date] = date.today) -> None:
        self._path, self._today = path, today

    def paths(self, inp):
        return [(self._path, AccessMode.READ)] if self._path else []

    def run(self, inp):
        if not self._path:
            return ToolResult(ok=False, error="No task file is set in config/productivity.yaml.")
        text = _read(self._path)
        if text is None:
            return ToolResult(ok=False, error=f"Task file not found or too large: {self._path}")
        today = self._today()
        rows = []
        for t in parse_tasks(text):
            if t.done and not inp.include_done:
                continue
            status = "done" if t.done else ("overdue" if t.due and t.due < today else
                     "due soon" if t.due and t.due <= today + timedelta(days=3) else "open")
            rows.append({"text": t.text, "due": t.due.isoformat() if t.due else None, "status": status})
        rows.sort(key=lambda r: (r["due"] is None, r["due"] or ""))
        return ToolResult(ok=True, data={"tasks": rows[:100]})
