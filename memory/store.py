"""Explicit-notes memory in SQLite (FTS5). Secret-looking text is refused."""

from __future__ import annotations

import json
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

_SECRET_PATTERNS = [
    re.compile(r"(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}|eyJ[A-Za-z0-9_-]{20,}\.)"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b(?:\d[ -]?){13,19}\b"),  # card-number-like digit runs
    re.compile(r"(pass(word)?|passwd|pin|secret|api[_ -]?key|token)\s*(is|=|:)\s*\S+", re.I),
]


class SecretRefused(ValueError):
    pass


def looks_secret(text: str) -> bool:
    return any(p.search(text) for p in _SECRET_PATTERNS)


_STOP = frozenset("a an the is are was were am be to of in on at for and or my me i you your it its do does did what when where who how which that this with about".split())


def _fts_query(q: str) -> str:
    words = [w for w in re.findall(r"\w+", q.lower()) if w not in _STOP]
    return " OR ".join(f'"{w}"' for w in words[:8])


class MemoryStore:
    def __init__(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._db.execute("CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, ts TEXT, text TEXT NOT NULL)")
            self._db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(text, content='notes', content_rowid='id')")
            self._db.commit()

    def add(self, text: str) -> int:
        text = text.strip()
        if not text:
            raise ValueError("empty note")
        if len(text) > 2000:
            raise ValueError("note too long (max 2000 characters)")
        if looks_secret(text):
            raise SecretRefused("This looks like a password, key or card number. I don't store those.")
        with self._lock:
            cur = self._db.execute("INSERT INTO notes(ts, text) VALUES(?,?)",
                                   (datetime.now(timezone.utc).isoformat(), text))
            self._db.execute("INSERT INTO notes_fts(rowid, text) VALUES(?,?)", (cur.lastrowid, text))
            self._db.commit()
            return cur.lastrowid

    def search(self, query: str, k: int = 5) -> list[dict]:
        q = _fts_query(query)
        if not q:
            return []
        with self._lock:
            rows = self._db.execute(
                "SELECT n.id, n.ts, n.text FROM notes_fts f JOIN notes n ON n.id=f.rowid "
                "WHERE notes_fts MATCH ? ORDER BY rank LIMIT ?", (q, k)).fetchall()
        return [{"id": i, "ts": t, "text": x} for i, t, x in rows]

    def list(self, limit: int = 50) -> list[dict]:
        with self._lock:
            rows = self._db.execute("SELECT id, ts, text FROM notes ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": i, "ts": t, "text": x} for i, t, x in rows]

    def get(self, note_id: int) -> dict | None:
        with self._lock:
            r = self._db.execute("SELECT id, ts, text FROM notes WHERE id=?", (note_id,)).fetchone()
        return {"id": r[0], "ts": r[1], "text": r[2]} if r else None

    def delete(self, note_id: int) -> bool:
        with self._lock:
            r = self._db.execute("SELECT text FROM notes WHERE id=?", (note_id,)).fetchone()
            if not r:
                return False
            self._db.execute("INSERT INTO notes_fts(notes_fts, rowid, text) VALUES('delete', ?, ?)", (note_id, r[0]))
            self._db.execute("DELETE FROM notes WHERE id=?", (note_id,))
            self._db.commit()
        return True

    def export(self, path: str | Path) -> int:
        notes = self.list(limit=1_000_000)
        Path(path).write_text(json.dumps(notes, indent=2, ensure_ascii=False), encoding="utf-8")
        return len(notes)

    def close(self) -> None:
        self._db.close()
