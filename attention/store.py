"""Reminders in SQLite. Secret-looking text is refused."""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime
from pathlib import Path

from memory.store import SecretRefused, looks_secret

MAX_PENDING = 200
MAX_TEXT = 300


class ReminderStore:
    def __init__(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._db.execute("CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY AUTOINCREMENT, "
                             "text TEXT NOT NULL, due TEXT NOT NULL, fired INTEGER NOT NULL DEFAULT 0)")
            self._db.commit()

    def add(self, text: str, due: datetime) -> int:
        text = text.strip()
        if not text or len(text) > MAX_TEXT:
            raise ValueError(f"Reminder text must be 1-{MAX_TEXT} characters.")
        if looks_secret(text):
            raise SecretRefused("That looks like a secret (password, key or card number); I will not store it.")
        with self._lock:
            n = self._db.execute("SELECT COUNT(*) FROM reminders WHERE fired=0").fetchone()[0]
            if n >= MAX_PENDING:
                raise ValueError("Too many pending reminders.")
            cur = self._db.execute("INSERT INTO reminders(text, due) VALUES(?,?)", (text, due.isoformat(timespec="seconds")))
            self._db.commit()
            return int(cur.lastrowid)

    def get(self, rid: int) -> dict | None:
        with self._lock:
            r = self._db.execute("SELECT id,text,due,fired FROM reminders WHERE id=?", (rid,)).fetchone()
        return {"id": r[0], "text": r[1], "due": r[2], "fired": bool(r[3])} if r else None

    def pending(self) -> list[dict]:
        with self._lock:
            rows = self._db.execute("SELECT id,text,due FROM reminders WHERE fired=0 ORDER BY due,id").fetchall()
        return [{"id": r[0], "text": r[1], "due": r[2]} for r in rows]

    def due(self, now: datetime) -> list[dict]:
        iso = now.isoformat(timespec="seconds")
        return [r for r in self.pending() if r["due"] <= iso]

    def mark_fired(self, rid: int) -> None:
        with self._lock:
            self._db.execute("UPDATE reminders SET fired=1 WHERE id=?", (rid,))
            self._db.commit()

    def cancel(self, rid: int) -> bool:
        with self._lock:
            cur = self._db.execute("DELETE FROM reminders WHERE id=? AND fired=0", (rid,))
            self._db.commit()
            return cur.rowcount > 0

    def close(self) -> None:
        with self._lock:
            self._db.close()
