"""Orchestrator (Phase 3: conversation only; tools arrive in Phase 4).

request.received -> prompt -> Router -> provider -> reply.ready. Respects
e-stop and pause. Conversation history is kept in memory only.
"""

from __future__ import annotations

import logging
import threading
from collections import deque

from ai.provider import Message, ProviderError
from ai.router import Router, TaskProfile
from ai.tokens import TokenTracker
from core.bus import EventBus, Topics
from core.types import Event, Origin, UserRequest
from security.estop import Stopped

log = logging.getLogger("sentinex.orchestrator")

SYSTEM = ("You are Sentinex, a personal assistant running locally on the user's PC. "
          "Answer briefly and plainly. You cannot take actions on the computer yet; "
          "say so if asked to. Reply in the user's language ({lang}).")


class Orchestrator:
    def __init__(self, bus: EventBus, control, router: Router, tracker: TokenTracker | None = None,
                 executor=None, history_turns: int = 6) -> None:
        self._bus, self._control, self._router, self._tracker = bus, control, router, tracker
        self._executor = executor
        self._hist: deque[Message] = deque(maxlen=history_turns * 2)
        self._lock = threading.Lock()
        bus.subscribe(Topics.REQUEST_RECEIVED, self._on_request)

    def _on_request(self, ev: Event) -> None:
        req = ev.payload
        if not isinstance(req, UserRequest):
            return
        if self._executor:
            self._executor.submit(self.handle, req)
        else:
            self.handle(req)

    def handle(self, req: UserRequest) -> str | None:
        try:
            self._control.checkpoint()
            provider = self._router.choose(TaskProfile(private=True))
            with self._lock:
                msgs = [Message("system", SYSTEM.format(lang=req.language)), *self._hist,
                        Message("user", req.text)]
            comp = provider.complete(msgs)
            self._control.checkpoint()  # a stop during generation discards the reply
        except Stopped:
            return None
        except ProviderError as e:
            log.warning("no reply: %s", e)
            return self._reply(req, "I can't reach my language model right now.", ok=False)
        if self._tracker:
            self._tracker.record(comp)
        with self._lock:
            self._hist.extend([Message("user", req.text), Message("assistant", comp.text)])
        return self._reply(req, comp.text, ok=True)

    def _reply(self, req: UserRequest, text: str, ok: bool) -> str:
        self._bus.publish(Event(
            topic=Topics.REPLY_READY,
            payload={"request_id": req.id, "text": text, "origin": req.origin.value,
                     "language": req.language, "ok": ok},
            source_module="core.orchestrator"))
        return text
