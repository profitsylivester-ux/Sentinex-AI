"""PolicyEngine: pure, deterministic authorization. Never calls an LLM.

Order: unknown tool -> DENY; any path denied by PathGuard -> DENY; then the
tier rules from ARCHITECTURE §5. Remote origin is stricter than local.
"""

from __future__ import annotations

from core.tools import ToolRegistry
from core.types import ActionRequest, Decision, Origin, Outcome, Tier
from security.path_guard import PathGuard


def _d(outcome: Outcome, tier: Tier, rule: str, why: str) -> Decision:
    return Decision(outcome=outcome, tier=tier, rule_id=rule, explanation=why)


class PolicyEngine:
    def __init__(self, registry: ToolRegistry, guard: PathGuard, url_guard=None) -> None:
        self._reg, self._guard, self._urls = registry, guard, url_guard

    def evaluate(self, action: ActionRequest) -> Decision:
        tool = self._reg.get(action.tool)
        if tool is None:
            return _d(Outcome.DENY, Tier.PRIVILEGED, "policy.unknown_tool", f"Unknown tool '{action.tool}'.")
        try:
            inp = tool.InputModel.model_validate(action.args)
            paths = tool.paths(inp)
            urls = tool.urls(inp)
        except Exception:
            return _d(Outcome.DENY, tool.tier, "policy.bad_args", "Arguments do not match the tool's input.")
        tier = tool.tier_for(inp)
        for raw, mode in paths:
            pd = self._guard.check(raw, mode, purpose=action.tool)
            if pd.outcome == Outcome.DENY:
                return pd
            if pd.outcome == Outcome.CONFIRM:
                tier = max(tier, Tier.CONFIRM)
        for u in urls:
            v = self._urls.check(u) if self._urls else None
            if v is None or not v.ok:
                why = v.reason if v else "Web access is not configured."
                return _d(Outcome.DENY, tier, "web.denied", why)
        remote = action.origin == Origin.REMOTE
        if tier == Tier.PRIVILEGED:
            if remote:
                return _d(Outcome.DENY, tier, "policy.remote_privileged", "Privileged actions cannot be started remotely.")
            return _d(Outcome.CONFIRM, tier, "policy.tier4", "Privileged action: confirmation required.")
        if tier == Tier.CONFIRM:
            return _d(Outcome.CONFIRM, tier, "policy.tier3", "Confirmation required.")
        if tier == Tier.LOW_RISK and remote:
            return _d(Outcome.CONFIRM, tier, "policy.remote_tier2", "Low-risk action from a remote device: confirm.")
        return _d(Outcome.ALLOW, tier, "policy.allow", "Allowed.")
