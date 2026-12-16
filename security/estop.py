"""Emergency stop and pause.

Long-running work calls `control.checkpoint()` regularly; it raises `Stopped`
after an emergency stop and blocks while paused. E-stop latches until the user
explicitly resets it from the UI.
"""

from __future__ import annotations

import threading

from core.bus import EventBus, Topics
from core.types import Event


class Stopped(Exception):
    """Raised inside workers after an emergency stop."""


class SystemControl:
    def __init__(self, bus: EventBus | None = None, audit=None) -> None:
        self._stop = threading.Event()
        self._running = threading.Event()
        self._running.set()
        self._bus, self._audit = bus, audit

    # --- state
    @property
    def stopped(self) -> bool:
        return self._stop.is_set()

    @property
    def paused(self) -> bool:
        return not self._running.is_set()

    # --- commands
    def emergency_stop(self, origin: str = "local_ui") -> None:
        self._stop.set()
        self._running.set()  # wake paused workers so they see the stop
        self._emit(Topics.SYSTEM_ESTOP, "emergency_stop", origin)

    def reset(self, origin: str = "local_ui") -> None:
        self._stop.clear()
        self._emit(Topics.SYSTEM_RESUME, "estop_reset", origin)

    def pause(self, origin: str = "local_ui") -> None:
        if not self.stopped:
            self._running.clear()
            self._emit(Topics.SYSTEM_PAUSE, "pause", origin)

    def resume(self, origin: str = "local_ui") -> None:
        self._running.set()
        self._emit(Topics.SYSTEM_RESUME, "resume", origin)

    # --- for workers
    def checkpoint(self, timeout: float | None = None) -> None:
        if self._stop.is_set():
            raise Stopped()
        self._running.wait(timeout)
        if self._stop.is_set():
            raise Stopped()

    def _emit(self, topic: str, name: str, origin: str) -> None:
        if self._audit:
            self._audit.record(name, origin=origin, outcome="ok")
        if self._bus:
            self._bus.publish(Event(topic=topic, source_module="security.estop"))
