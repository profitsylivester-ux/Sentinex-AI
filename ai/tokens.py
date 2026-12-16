"""Token usage log in SQLite (on D:) and a short markdown summary."""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from ai.provider import Completion


class TokenTracker:
    def __init__(self, db_path: str | Path) -> None:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(db_path), check_same_thread=False)
        self._lock = threading.Lock()
        self._db.execute("CREATE TABLE IF NOT EXISTS usage(ts TEXT, provider TEXT, model TEXT, tin INT, tout INT)")
        self._db.commit()

    def record(self, c: Completion) -> None:
        with self._lock:
            self._db.execute("INSERT INTO usage VALUES(?,?,?,?,?)",
                             (datetime.now(timezone.utc).isoformat(), c.provider, c.model, c.tokens_in, c.tokens_out))
            self._db.commit()

    def totals(self) -> dict[str, tuple[int, int, int]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT provider||'/'||model, COUNT(*), SUM(tin), SUM(tout) FROM usage GROUP BY 1").fetchall()
        return {k: (n, i or 0, o or 0) for k, n, i, o in rows}

    def summary_markdown(self) -> str:
        lines = ["# TOKEN_USAGE", "", "| Model | Calls | Tokens in | Tokens out |", "|---|---|---|---|"]
        lines += [f"| {k} | {n} | {i} | {o} |" for k, (n, i, o) in sorted(self.totals().items())]
        return "\n".join(lines) + "\n"

    def close(self) -> None:
        self._db.close()
