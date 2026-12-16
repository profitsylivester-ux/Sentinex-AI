"""Confirmation broker: a worker asks, the user answers in the UI (or phone).

`request()` blocks the calling worker thread until the user approves, denies,
the request times out (= deny), or emergency stop fires (= deny).
The LLM can never answer a confirmation; only `answer()` from a UI does.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field

from core.bus import EventBus
from core.types import ActionRequest, Decision, Event

TOPIC_PENDING = "confirm.pending"
TOPIC_RESOLVED = "confirm.resolved"


@dataclass
class Pending:
    id: str
    action: ActionRequest
    decision: Decision
    summary: str
    _done: threading.Event = field(default_factory=threading.Event)
    approved: bool = False


class ConfirmationBroker:
    def __init__(self, bus: EventBus, audit=None, control=None) -> None:
        self._bus, self._audit, self._control = bus, audit, control
        self._pending: dict[str, Pending] = {}
        self._lock = threading.Lock()

    def pending(self) -> list[Pending]:
        with self._lock:
            return list(self._pending.values())

    def request(self, action: ActionRequest, decision: Decision, summary: str,
                timeout: float = 120.0) -> bool:
        p = Pending(id=uuid.uuid4().hex, action=action, decision=decision, summary=summary)
        with self._lock:
            self._pending[p.id] = p
        self._bus.publish(Event(topic=TOPIC_PENDING, payload=p, source_module="security.confirmations"))
        waited = 0.0
        while not p._done.wait(0.1):
            waited += 0.1
            if waited >= timeout or (self._control and self._control.stopped):
                self._resolve(p.id, False, reason="timeout" if waited >= timeout else "estop")
                break
        return p.approved

    def answer(self, pending_id: str, approved: bool, origin: str = "local_ui") -> bool:
        return self._resolve(pending_id, approved, reason="user", origin=origin)

    def _resolve(self, pid: str, approved: bool, reason: str, origin: str = "system") -> bool:
        with self._lock:
            p = self._pending.pop(pid, None)
        if p is None:
            return False
        p.approved = approved
        p._done.set()
        if self._audit:
            self._audit.record("confirmation", origin=origin,
                               outcome="approved" if approved else "denied",
                               detail={"tool": p.action.tool, "rule": p.decision.rule_id, "reason": reason})
        self._bus.publish(Event(topic=TOPIC_RESOLVED, payload=p, source_module="security.confirmations"))
        return True
