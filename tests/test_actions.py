import os
from pathlib import Path

import pytest

from ai.provider import FakeProvider
from ai.router import Router
from core.bus import EventBus, Topics
from core.executor import ActionExecutor
from core.intent import parse_intent
from core.orchestrator import Orchestrator
from core.tools import Tool, ToolRegistry
from core.types import ActionRequest, Event, Origin, Outcome, Tier, ToolResult, UserRequest
from core.app_context import build_context
from security.path_guard import BlockedSet
from security.policy import PolicyEngine
from tools.fs_tools import Empty, FindFiles, ListFolder, ReadTextFile, SystemStatus

BASE = Path(__file__).resolve().parent.parent


@pytest.fixture
def rig(tmp_path):
    import shutil
    (tmp_path / "config").mkdir()
    shutil.copy(BASE / "config" / "folders.yaml", tmp_path / "config" / "folders.yaml")
    ctx = build_context(tmp_path, BlockedSet(query_ok=True))
    reg = ToolRegistry()
    for t in (ListFolder(), ReadTextFile(), FindFiles(ctx.guard), SystemStatus()):
        reg.register(t)
    pol = PolicyEngine(reg, ctx.guard)
    ex = ActionExecutor(ctx.bus, ctx.control, reg, pol, ctx.confirmations, ctx.audit, confirm_timeout=2)
    ctx.reg, ctx.pol, ctx.ex = reg, pol, ex
    yield ctx
    ctx.pool.shutdown(wait=False)


def act(tool, origin=Origin.LOCAL_UI, **args):
    return ActionRequest(tool=tool, args=args, origin=origin)


def test_unknown_tool_denied(rig):
    d = rig.pol.evaluate(act("format_disk"))
    assert d.outcome == Outcome.DENY and d.rule_id == "policy.unknown_tool"


def test_bad_args_denied(rig):
    assert rig.pol.evaluate(act("list_folder")).rule_id == "policy.bad_args"


def test_read_in_sentinex_data_allowed_and_blocked_path_denied(rig):
    assert rig.pol.evaluate(act("list_folder", path=str(rig.base))).outcome == Outcome.ALLOW
    assert rig.pol.evaluate(act("list_folder", path="C:\\Windows\\..\\Users\\Faida\\.ssh")).outcome == Outcome.DENY
    assert rig.pol.evaluate(act("read_text_file", path="\\\\server\\share\\x.txt")).outcome == Outcome.DENY


def test_list_and_read_work_and_are_verified(rig):
    (rig.base / "data").mkdir(exist_ok=True)
    f = rig.base / "data" / "note.txt"; f.write_text("hello world", encoding="utf-8")
    r = rig.ex.execute(act("list_folder", path=str(rig.base / "data")))
    assert r.ok and r.verified and any(i["name"] == "note.txt" for i in r.data["items"])
    r = rig.ex.execute(act("read_text_file", path=str(f)))
    assert r.ok and r.data["text"] == "hello world"


def test_binary_file_refused(rig):
    (rig.base / "data").mkdir(exist_ok=True)
    f = rig.base / "data" / "b.bin"; f.write_bytes(b"ab\x00cd")
    r = rig.ex.execute(act("read_text_file", path=str(f)))
    assert not r.ok and "binary" in r.error.lower()


def test_find_files_caps_and_matches(rig):
    d = rig.base / "data" / "f"; d.mkdir(parents=True, exist_ok=True)
    for i in range(5):
        (d / f"a{i}.log").write_text("x")
    r = rig.ex.execute(act("find_files", root=str(d), pattern="*.log"))
    assert r.ok and len(r.data["matches"]) == 5
    small = FindFiles(rig.guard, max_results=2)
    assert len(small.run(small.InputModel(root=str(d), pattern="*.log")).data["matches"]) == 2


def test_denied_action_reports_reason_and_audits(rig):
    r = rig.ex.execute(act("list_folder", path="\\\\server\\share"))
    assert not r.ok and r.error.startswith("Denied")
    assert rig.audit.verify()[0] is True


def test_remote_tier_rules(rig):
    class W(Tool):
        name, tier, InputModel = "t2", Tier.LOW_RISK, Empty
        def run(self, inp): return ToolResult(ok=True)
    rig.reg.register(W())
    assert rig.pol.evaluate(act("t2")).outcome == Outcome.ALLOW
    assert rig.pol.evaluate(act("t2", Origin.REMOTE)).outcome == Outcome.CONFIRM
    assert rig.pol.evaluate(act("system_status", Origin.REMOTE)).outcome == Outcome.ALLOW


def _tier(tier, ran):
    class T(Tool):
        name, InputModel = f"tier{int(tier)}", Empty
        def run(self, inp): ran.append(1); return ToolResult(ok=True)
    T.tier = tier
    return T()


def test_confirm_flow_declined_approved_and_privileged_remote_denied(rig):
    ran = []
    rig.reg.register(_tier(Tier.CONFIRM, ran)); rig.reg.register(_tier(Tier.PRIVILEGED, ran))
    # declined by timeout (2 s): tool must not run
    assert not rig.ex.execute(act("tier3")).ok and ran == []
    # approved: answer as soon as the request appears
    import threading, time
    def approve():
        for _ in range(100):
            p = rig.confirmations.pending()
            if p:
                rig.confirmations.answer(p[0].id, True); return
            time.sleep(0.02)
    th = threading.Thread(target=approve); th.start()
    assert rig.ex.execute(act("tier3")).ok and ran == [1]; th.join()
    assert rig.pol.evaluate(act("tier4", Origin.REMOTE)).outcome == Outcome.DENY
    assert rig.pol.evaluate(act("tier4")).outcome == Outcome.CONFIRM


def test_estop_stops_action(rig):
    rig.control.emergency_stop()
    r = rig.ex.execute(act("system_status"))
    assert not r.ok and r.error == "Stopped."


def test_tool_exception_becomes_failed_result(rig):
    class Boom(Tool):
        name, tier, InputModel = "boom", Tier.READ_ONLY, Empty
        def run(self, inp): raise RuntimeError("bad")
    rig.reg.register(Boom())
    r = rig.ex.execute(act("boom"))
    assert not r.ok and "RuntimeError" in r.error


@pytest.mark.parametrize("text,tool,args", [
    ("list files in D:\\Sentinex", "list_folder", {"path": "D:\\Sentinex"}),
    ('show "D:\\My Docs"', "list_folder", {"path": "D:\\My Docs"}),
    ("read D:\\Sentinex\\README.md", "read_text_file", {"path": "D:\\Sentinex\\README.md"}),
    ("find *.py in D:\\Sentinex", "find_files", {"pattern": "*.py", "root": "D:\\Sentinex"}),
    ("system status", "system_status", {}),
])
def test_intent_rules(text, tool, args):
    a = parse_intent(UserRequest(text=text, origin=Origin.VOICE))
    assert a.tool == tool and a.args == args and a.origin == Origin.VOICE


def test_free_text_is_not_an_action():
    assert parse_intent(UserRequest(text="tell me a joke", origin=Origin.LOCAL_UI)) is None
    assert parse_intent(UserRequest(text="delete everything on C:\\", origin=Origin.LOCAL_UI)) is None


def test_orchestrator_runs_action_instead_of_chat(rig):
    prov = FakeProvider(reply="chat")
    Orchestrator(rig.bus, rig.control, Router([prov]), actions=rig.ex)
    out = []
    rig.bus.subscribe(Topics.REPLY_READY, lambda e: out.append(e.payload["text"]))
    rig.bus.publish(Event(topic=Topics.REQUEST_RECEIVED,
                          payload=UserRequest(text=f"list files in {rig.base}", origin=Origin.LOCAL_UI)))
    rig.bus.publish(Event(topic=Topics.REQUEST_RECEIVED,
                          payload=UserRequest(text="hello", origin=Origin.LOCAL_UI)))
    assert "items" in out[0] and out[1] == "chat" and len(prov.calls) == 1


def test_orchestrator_reports_denied_action_honestly(rig):
    Orchestrator(rig.bus, rig.control, Router([FakeProvider()]), actions=rig.ex)
    out = []
    rig.bus.subscribe(Topics.REPLY_READY, lambda e: out.append(e.payload["text"]))
    rig.bus.publish(Event(topic=Topics.REQUEST_RECEIVED,
                          payload=UserRequest(text='list files in "\\\\server\\share"', origin=Origin.LOCAL_UI)))
    assert "couldn't" in out[0] and "Denied" in out[0]
