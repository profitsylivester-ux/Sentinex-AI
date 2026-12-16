import json
import threading
import time

import pytest

from core.bus import EventBus, Topics
from monitoring.system_monitor import snapshot
from security.audit import AuditLog, redact
from security.estop import Stopped, SystemControl


def test_audit_chain_and_tamper(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    for i in range(3):
        log.record("test", detail={"i": i})
    assert log.verify() == (True, 3)
    # reopening continues the chain
    AuditLog(tmp_path / "audit.jsonl").record("more")
    assert log.verify() == (True, 4)
    # tamper with entry 2
    lines = (tmp_path / "audit.jsonl").read_text().splitlines()
    e = json.loads(lines[1]); e["detail"]["i"] = 99
    lines[1] = json.dumps(e, sort_keys=True)
    (tmp_path / "audit.jsonl").write_text("\n".join(lines) + "\n")
    assert log.verify() == (False, 1)


def test_redaction():
    r = redact({"api_key": "abc", "msg": "key sk-abcdefghijklmnopqrstu here", "n": [{"password": "x"}]})
    assert r["api_key"] == "[REDACTED]" and "sk-" not in r["msg"] and r["n"][0]["password"] == "[REDACTED]"


def test_estop_stops_worker_and_publishes(tmp_path):
    bus, seen = EventBus(), []
    bus.subscribe(Topics.SYSTEM_ESTOP, seen.append)
    ctl = SystemControl(bus, AuditLog(tmp_path / "a.jsonl"))
    result = {}

    def worker():
        try:
            for _ in range(1000):
                ctl.checkpoint(); time.sleep(0.01)
            result["r"] = "finished"
        except Stopped:
            result["r"] = "stopped"

    t = threading.Thread(target=worker); t.start()
    time.sleep(0.05); ctl.emergency_stop(); t.join(2)
    assert result["r"] == "stopped" and len(seen) == 1
    with pytest.raises(Stopped):
        ctl.checkpoint()
    ctl.reset(); ctl.checkpoint()  # no raise after reset


def test_pause_blocks_then_resume():
    ctl = SystemControl()
    ctl.pause()
    t0 = time.perf_counter(); ctl.checkpoint(timeout=0.2)
    assert time.perf_counter() - t0 >= 0.18
    ctl.resume(); t0 = time.perf_counter(); ctl.checkpoint(timeout=1)
    assert time.perf_counter() - t0 < 0.1


def test_estop_wakes_paused_worker():
    ctl = SystemControl(); ctl.pause(); out = {}

    def w():
        try:
            ctl.checkpoint()
        except Stopped:
            out["s"] = True
    t = threading.Thread(target=w); t.start(); time.sleep(0.05)
    ctl.emergency_stop(); t.join(1)
    assert out.get("s")


def test_snapshot_live():
    s = snapshot()
    assert 0 <= s.cpu_percent <= 100 and s.ram_total_gb > 30
    assert {d.drive for d in s.disks} == {"C:", "D:"}
