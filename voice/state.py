"""Voice state machine: six states, legal transitions only.

Every accepted change publishes `voice.state` on the bus. Moving to the state
already held is a no-op (nothing published). OFF is always reachable so an
e-stop or a stop request can close the mic from anywhere.
"""

from __future__ import annotations

import threading
from enum import Enum

from core.bus import EventBus
from core.types import Event

TOPIC = "voice.state"


class VoiceState(str, Enum):
    OFF = "OFF"
    IDLE = "IDLE"
    WAKE = "WAKE"
    LISTENING = "LISTENING"
    THINKING = "THINKING"
    SPEAKING = "SPEAKING"


S = VoiceState

_ALLOWED: dict[VoiceState, frozenset[VoiceState]] = {
    S.OFF: frozenset({S.IDLE}),
    S.IDLE: frozenset({S.WAKE, S.LISTENING, S.SPEAKING, S.OFF}),  # LISTENING = push-to-talk; SPEAKING = unprompted speech
    S.WAKE: frozenset({S.LISTENING, S.IDLE, S.OFF}),
    S.LISTENING: frozenset({S.THINKING, S.IDLE, S.OFF}),    # IDLE = cancelled or empty
    S.THINKING: frozenset({S.SPEAKING, S.IDLE, S.OFF}),
    S.SPEAKING: frozenset({S.IDLE, S.LISTENING, S.OFF}),    # LISTENING = barge-in
}


class IllegalTransition(RuntimeError):
    pass


class VoiceStateMachine:
    def __init__(self, bus: EventBus) -> None:
        self._bus = bus
        self._state = S.OFF
        self._lock = threading.Lock()

    @property
    def state(self) -> VoiceState:
        return self._state

    def can(self, new: VoiceState) -> bool:
        return new in _ALLOWED[self._state]

    def go(self, new: VoiceState, reason: str = "") -> bool:
        """Move to `new`. Returns True if the state changed, False if already there.
        Raises IllegalTransition for a move the table does not allow."""
        with self._lock:
            old = self._state
            if new == old:
                return False
            if new not in _ALLOWED[old]:
                raise IllegalTransition(f"{old.value} -> {new.value}")
            self._state = new
        self._bus.publish(Event(
            topic=TOPIC,
            payload={"state": new.value, "previous": old.value, "reason": reason},
            source_module="voice.state",
        ))
        return True

    def force_off(self, reason: str = "") -> bool:
        """Always allowed (e-stop path)."""
        return self.go(S.OFF, reason)
