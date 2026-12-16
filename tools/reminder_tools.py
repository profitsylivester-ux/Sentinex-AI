"""Reminder tools: add (tier 2), list (tier 1), cancel (tier 3, confirmed)."""

from __future__ import annotations

from datetime import datetime
from typing import Callable

from pydantic import BaseModel, Field

from attention.store import ReminderStore
from attention.when import MAX_AHEAD
from core.tools import Tool
from core.types import Tier, ToolResult
from memory.store import SecretRefused


class AddIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    due: str = Field(min_length=10, max_length=40)  # ISO local time


class IdIn(BaseModel):
    reminder_id: int = Field(ge=1)


class Empty(BaseModel):
    pass


class AddReminder(Tool):
    name, tier, InputModel = "add_reminder", Tier.LOW_RISK, AddIn
    description = "Set a reminder that shows (and speaks) at a given time."

    def __init__(self, store: ReminderStore, now: Callable[[], datetime] = datetime.now) -> None:
        self._s, self._now = store, now

    def run(self, inp):
        try:
            due = datetime.fromisoformat(inp.due)
        except ValueError:
            return ToolResult(ok=False, error="I could not understand that time.")
        now = self._now()
        if due.tzinfo is not None or due <= now or due - now > MAX_AHEAD:
            return ToolResult(ok=False, error="The reminder time must be in the future, within a year.")
        try:
            rid = self._s.add(inp.text, due)
        except (SecretRefused, ValueError) as e:
            return ToolResult(ok=False, error=str(e))
        return ToolResult(ok=True, data={"id": rid, "text": inp.text.strip(), "due": due.isoformat(timespec="minutes")})

    def verify(self, inp, result):
        r = self._s.get(result.data["id"]) if result.ok else None
        return bool(r and not r["fired"])


class ListReminders(Tool):
    name, tier, InputModel = "list_reminders", Tier.READ_ONLY, Empty
    description = "List pending reminders."

    def __init__(self, store: ReminderStore) -> None:
        self._s = store

    def run(self, inp):
        return ToolResult(ok=True, data={"reminders": self._s.pending()[:50]})


class CancelReminder(Tool):
    name, tier, InputModel = "cancel_reminder", Tier.CONFIRM, IdIn
    description = "Cancel one pending reminder by its number."

    def __init__(self, store: ReminderStore) -> None:
        self._s = store

    def run(self, inp):
        if not self._s.cancel(inp.reminder_id):
            return ToolResult(ok=False, error="No pending reminder with that number.")
        return ToolResult(ok=True, data={"id": inp.reminder_id})

    def verify(self, inp, result):
        return self._s.get(inp.reminder_id) is None
