"""In-process publish/subscribe event bus.

Handlers run synchronously in the publisher's thread by default. A handler
that raises is logged and isolated: it never breaks other subscribers or the
publisher. GUI code bridges events onto the Qt thread itself (interface/bridge.py).
"""

from __future__ import annotations

import logging
import threading
from collections import defaultdict
from typing import Callable

from core.types import Event

log = logging.getLogger("sentinex.bus")

Handler = Callable[[Event], None]

WILDCARD = "*"


class Subscription:
    def __init__(self, bus: "EventBus", topic: str, handler: Handler) -> None:
        self._bus, self.topic, self.handler = bus, topic, handler

    def cancel(self) -> None:
        self._bus._remove(self)


class EventBus:
    def __init__(self) -> None:
        self._subs: dict[str, list[Subscription]] = defaultdict(list)
        self._lock = threading.RLock()

    def subscribe(self, topic: str, handler: Handler) -> Subscription:
        """Subscribe to an exact topic, or "*" for every event."""
        sub = Subscription(self, topic, handler)
        with self._lock:
            self._subs[topic].append(sub)
        return sub

    def publish(self, event: Event) -> int:
        """Deliver to subscribers; returns how many handlers ran without error."""
        with self._lock:
            targets = list(self._subs.get(event.topic, ())) + list(self._subs.get(WILDCARD, ()))
        ok = 0
        for sub in targets:
            try:
                sub.handler(event)
                ok += 1
            except Exception:  # isolate faulty handlers
                log.exception("Handler for %s failed", event.topic)
        return ok

    def _remove(self, sub: Subscription) -> None:
        with self._lock:
            lst = self._subs.get(sub.topic, [])
            if sub in lst:
                lst.remove(sub)


# Core topic names (ARCHITECTURE.md §4)
class Topics:
    REQUEST_RECEIVED = "request.received"
    ACTION_PROPOSED = "action.proposed"
    ACTION_DECIDED = "action.decided"
    ACTION_EXECUTED = "action.executed"
    REPLY_READY = "reply.ready"
    MONITOR_SNAPSHOT = "monitor.snapshot"
    SYSTEM_ESTOP = "system.estop"
    SYSTEM_PAUSE = "system.pause"
    SYSTEM_RESUME = "system.resume"
