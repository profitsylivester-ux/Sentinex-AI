"""Transport-independent remote command handler. Read-only allowlist, no language model."""

from __future__ import annotations

from core.intent import format_result, parse_intent
from core.types import Origin, UserRequest
from remote.auth import Guard

ALLOWED_TOOLS = frozenset({"system_status", "read_agenda", "list_tasks", "list_reminders"})
MAX_REPLY = 1500
HELP = "Remote supports only: status, agenda [today|tomorrow|this week], tasks, reminders."


class RemoteGateway:
    def __init__(self, guard: Guard, actions, control, audit=None) -> None:
        self._guard, self._actions, self._control, self._audit = guard, actions, control, audit

    def _log(self, kind: str, **detail) -> None:
        if self._audit:
            self._audit.record(kind, origin=Origin.REMOTE.value, detail=detail)

    def handle(self, token: str, text: str) -> tuple[int, str]:
        """Returns (http-like status, reply text)."""
        ok, why = self._guard.check(token)
        if not ok:
            self._log("remote_rejected", reason=why)
            return (429 if "Locked" in why or "Too many" in why else 401), why
        if self._control.stopped or self._control.paused:
            return 503, "Sentinex is stopped or paused."
        text = (text or "").strip()
        if not text or len(text) > 200:
            return 400, HELP
        action = parse_intent(UserRequest(text=text, origin=Origin.REMOTE))
        if action is None or action.tool not in ALLOWED_TOOLS:
            self._log("remote_refused", chars=len(text))
            return 403, HELP
        action = action.model_copy(update={"origin": Origin.REMOTE})
        res = self._actions.execute(action)
        reply = format_result(action.tool, res.ok, res.data, res.error)
        return 200, reply[:MAX_REPLY]
