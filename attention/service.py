"""Fires due reminders as plain-text replies. Notification only: no actions, no network."""

from __future__ import annotations

import threading
from datetime import datetime, timedelta
from typing import Callable

from core.bus import EventBus, Topics
from core.types import Event
from attention.store import ReminderStore

MISSED_AFTER = timedelta(minutes=10)


class ReminderService:
    def __init__(self, bus: EventBus, control, store: ReminderStore, now: Callable[[], datetime] = datetime.now,
                 language: str = "en", interval: float = 5.0) -> None:
        self._bus, self._control, self._store, self._now = bus, control, store, now
        self._lang, self._interval = language, interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def tick(self) -> int:
        """Fire everything due. Returns how many fired. Does nothing while stopped or paused."""
        if self._control.stopped or self._control.paused:
            return 0
        now, n = self._now(), 0
        for r in self._store.due(now):
            late = now - datetime.fromisoformat(r["due"])
            label = "Missed reminder" if late > MISSED_AFTER else "Reminder"
            self._store.mark_fired(r["id"])  # mark first: never fire twice
            self._bus.publish(Event(topic=Topics.REPLY_READY, source_module="attention", payload={
                "request_id": f"reminder-{r['id']}", "text": f"{label}: {r['text']}",
                "origin": "local_ui", "language": self._lang, "ok": True}))
            n += 1
        return n

    def start(self) -> None:
        if self._thread:
            return
        def loop():
            while not self._stop.wait(self._interval):
                try:
                    self.tick()
                except Exception:
                    pass
        self._thread = threading.Thread(target=loop, daemon=True, name="reminders")
        self._thread.start()

    def shutdown(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
