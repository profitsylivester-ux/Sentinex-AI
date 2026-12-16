"""Moves EventBus events (any thread) onto the Qt GUI thread via a queued signal."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from core.bus import EventBus
from core.types import Event


class BusBridge(QObject):
    event = Signal(object)  # Event

    def __init__(self, bus: EventBus) -> None:
        super().__init__()
        self._sub = bus.subscribe("*", self._forward)

    def _forward(self, ev: Event) -> None:
        self.event.emit(ev)  # cross-thread emit -> queued delivery on GUI thread

    def close(self) -> None:
        self._sub.cancel()
