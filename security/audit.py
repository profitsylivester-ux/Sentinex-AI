"""Append-only, hash-chained audit log (data\\logs\\audit.jsonl).

Each line holds the SHA-256 of the previous line, so editing or deleting a past
entry breaks the chain and `verify()` reports it. Values that look like secrets
are redacted before writing.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SECRET_KEYS = re.compile(r"(pass(word)?|secret|token|api[_-]?key|auth|cookie|credential)", re.I)
_SECRET_VALUES = re.compile(r"(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}|eyJ[A-Za-z0-9_-]{20,}\.)")
GENESIS = "0" * 64


def redact(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: ("[REDACTED]" if _SECRET_KEYS.search(str(k)) else redact(v)) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [redact(v) for v in obj]
    if isinstance(obj, str):
        return _SECRET_VALUES.sub("[REDACTED]", obj)
    return obj


class AuditLog:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._last = self._read_last_hash()

    def _read_last_hash(self) -> str:
        if not self.path.exists() or self.path.stat().st_size == 0:
            return GENESIS
        with self.path.open("rb") as f:
            lines = f.read().splitlines()
        return json.loads(lines[-1])["hash"] if lines else GENESIS

    def record(self, event: str, *, origin: str = "system", detail: dict[str, Any] | None = None,
               outcome: str = "") -> dict[str, Any]:
        with self._lock:
            entry = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "event": event,
                "origin": origin,
                "outcome": outcome,
                "detail": redact(detail or {}),
                "prev": self._last,
            }
            body = json.dumps(entry, sort_keys=True, ensure_ascii=False)
            entry["hash"] = hashlib.sha256(body.encode()).hexdigest()
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
            self._last = entry["hash"]
            return entry

    def verify(self) -> tuple[bool, int]:
        """Returns (ok, number_of_valid_entries_before_first_break)."""
        if not self.path.exists():
            return True, 0
        prev, n = GENESIS, 0
        for line in self.path.read_text(encoding="utf-8").splitlines():
            e = json.loads(line)
            h = e.pop("hash")
            if e["prev"] != prev or hashlib.sha256(json.dumps(e, sort_keys=True, ensure_ascii=False).encode()).hexdigest() != h:
                return False, n
            prev, n = h, n + 1
        return True, n
