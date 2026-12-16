"""ActionExecutor: validate -> authorize -> confirm -> run -> verify -> audit.

The only place a tool is ever run. A tool failure becomes a failed ToolResult,
never a crash; a stop request ends the action quietly.
"""

from __future__ import annotations

import logging

from core.bus import EventBus
from core.tools import ToolRegistry
from core.types import ActionRequest, Decision, Event, Outcome, ToolResult
from security.estop import Stopped
from security.policy import PolicyEngine

log = logging.getLogger("sentinex.executor")

T_DECIDED, T_EXECUTED = "action.decided", "action.executed"


def _fail(msg: str) -> ToolResult:
    return ToolResult(ok=False, error=msg)


class ActionExecutor:
    def __init__(self, bus: EventBus, control, registry: ToolRegistry, policy: PolicyEngine,
                 confirmations, audit, confirm_timeout: float = 120.0) -> None:
        self._bus, self._control, self._reg = bus, control, registry
        self._policy, self._confirm, self._audit = policy, confirmations, audit
        self._timeout = confirm_timeout

    def execute(self, action: ActionRequest) -> ToolResult:
        origin = action.origin.value
        decision = self._policy.evaluate(action)
        self._bus.publish(Event(topic=T_DECIDED, payload=(action, decision), source_module="core.executor"))
        self._audit.record("action_decided", origin=origin, outcome=decision.outcome.value,
                           detail={"tool": action.tool, "rule": decision.rule_id})
        if decision.outcome == Outcome.DENY:
            return _fail(f"Denied: {decision.explanation}")
        tool = self._reg.get(action.tool)
        try:
            inp = tool.InputModel.model_validate(action.args)
            if decision.outcome == Outcome.CONFIRM:
                summary = f"{action.tool} {action.args} - {action.reason or decision.explanation}"
                if not self._confirm.request(action, decision, summary, timeout=self._timeout):
                    self._audit.record("action_declined", origin=origin, outcome="deny", detail={"tool": action.tool})
                    return _fail("Not approved.")
            self._control.checkpoint()
            result = tool.run(inp)
            verified = bool(tool.verify(inp, result)) if result.ok else False
            result = result.model_copy(update={"verified": verified})
        except Stopped:
            return _fail("Stopped.")
        except Exception as e:  # tool bugs must not crash the app
            log.exception("tool %s failed", action.tool)
            result = _fail(f"{type(e).__name__}: {e}")
        self._audit.record("action_executed", origin=origin, outcome="ok" if result.ok else "error",
                           detail={"tool": action.tool, "verified": result.verified})
        self._bus.publish(Event(topic=T_EXECUTED, payload=(action, result), source_module="core.executor"))
        return result
