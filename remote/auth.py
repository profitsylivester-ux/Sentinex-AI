"""Pairing token (hash only stored), lockout after failures, request rate limit."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import threading
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

MAX_FAILS = 5
LOCKOUT = timedelta(minutes=5)
RATE_PER_MIN = 20


def _h(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class TokenStore:
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    def create(self) -> str:
        """New token; replaces any old one. The plaintext is returned once and never stored."""
        tok = secrets.token_urlsafe(32)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps({"sha256": _h(tok)}), encoding="utf-8")
        return tok

    def revoke(self) -> None:
        self._path.unlink(missing_ok=True)

    def _hash(self) -> str | None:
        try:
            return json.loads(self._path.read_text(encoding="utf-8")).get("sha256")
        except (OSError, ValueError):
            return None

    def matches(self, token: str) -> bool:
        h = self._hash()
        return bool(h) and hmac.compare_digest(h, _h(token or ""))


class Guard:
    """Decides whether a request may proceed. Returns (ok, reason)."""

    def __init__(self, store: TokenStore, now: Callable[[], datetime] = datetime.now) -> None:
        self._store, self._now = store, now
        self._fails = 0
        self._locked_until: datetime | None = None
        self._times: deque[datetime] = deque()
        self._lock = threading.Lock()

    def check(self, token: str) -> tuple[bool, str]:
        with self._lock:
            now = self._now()
            if self._locked_until and now < self._locked_until:
                return False, "Locked after too many wrong tokens. Try later."
            while self._times and now - self._times[0] > timedelta(minutes=1):
                self._times.popleft()
            if len(self._times) >= RATE_PER_MIN:
                return False, "Too many requests. Slow down."
            self._times.append(now)
            if self._store.matches(token):
                self._fails = 0
                return True, ""
            self._fails += 1
            if self._fails >= MAX_FAILS:
                self._locked_until, self._fails = now + LOCKOUT, 0
            return False, "Not authorised."
