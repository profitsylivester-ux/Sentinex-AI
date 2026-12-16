import http.client, json
from datetime import datetime, timedelta

import pytest

from remote.auth import Guard, TokenStore, MAX_FAILS
from remote.gateway import RemoteGateway
from remote.server import make_server, serve_in_thread
from tests.test_actions import rig, act  # noqa: F401
from tools.productivity_tools import ListTasks
from tools.reminder_tools import AddReminder, ListReminders
from attention.store import ReminderStore
from tools.write_tools import MakeFolder


class Clock:
    def __init__(self): self.t = datetime(2026, 12, 16, 10, 0)
    def __call__(self): return self.t


@pytest.fixture
def gw(rig, tmp_path):
    store = TokenStore(tmp_path / "remote.json"); tok = store.create(); clock = Clock()
    rs = ReminderStore(tmp_path / "r.db")
    for t in (ListReminders(rs), AddReminder(rs), MakeFolder(), ListTasks(None)):
        rig.reg.register(t)
    rig.tok, rig.clock, rig.store = tok, clock, store
    rig.gw = RemoteGateway(Guard(store, clock), rig.ex, rig.control, rig.audit)
    return rig


def test_token_stored_as_hash_only(tmp_path):
    s = TokenStore(tmp_path / "t.json"); tok = s.create()
    assert tok not in (tmp_path / "t.json").read_text() and s.matches(tok)
    assert not s.matches("x") and not s.matches("")
    tok2 = s.create(); assert not s.matches(tok) and s.matches(tok2)
    s.revoke(); assert not s.matches(tok2)


def test_no_token_file_rejects_everything(rig, tmp_path):
    g = RemoteGateway(Guard(TokenStore(tmp_path / "none.json")), rig.ex, rig.control)
    assert g.handle("", "status")[0] == 401 and g.handle("anything", "status")[0] == 401


def test_status_works_with_token(gw):
    code, reply = gw.gw.handle(gw.tok, "status")
    assert code == 200 and "CPU" in reply


def test_read_only_allowlist(gw):
    for t in ("my reminders",):
        assert gw.gw.handle(gw.tok, t)[0] == 200
    for t in ("create folder D:\\x", "remind me to x in 5 minutes", "remember that x", "read https://python.org",
              "open notepad", "list files in D:\\", "tell me a joke", "cancel reminder 1", "delete everything"):
        code, reply = gw.gw.handle(gw.tok, t)
        assert code == 403 and "Remote supports" in reply, t


def test_bad_input(gw):
    assert gw.gw.handle(gw.tok, "")[0] == 400 and gw.gw.handle(gw.tok, "x" * 201)[0] == 400


def test_lockout_after_failures_then_recovers(gw):
    for _ in range(MAX_FAILS):
        assert gw.gw.handle("wrong", "status")[0] == 401
    assert gw.gw.handle(gw.tok, "status")[0] == 429  # even the right token is locked out
    gw.clock.t += timedelta(minutes=6)
    assert gw.gw.handle(gw.tok, "status")[0] == 200


def test_rate_limit(gw):
    codes = [gw.gw.handle(gw.tok, "status")[0] for _ in range(22)]
    assert codes[:20] == [200] * 20 and codes[20] == 429
    gw.clock.t += timedelta(minutes=2)
    assert gw.gw.handle(gw.tok, "status")[0] == 200


def test_refused_during_estop_and_pause(gw):
    gw.control.emergency_stop(); assert gw.gw.handle(gw.tok, "status")[0] == 503
    gw.control.reset(); gw.control.pause(); assert gw.gw.handle(gw.tok, "status")[0] == 503


def test_policy_still_blocks_remote_writes_even_if_gateway_were_bypassed(gw):
    from core.types import Origin, Outcome
    assert gw.pol.evaluate(act("make_folder", origin=Origin.REMOTE, path="D:\\x")).outcome != Outcome.ALLOW


def test_server_refuses_non_loopback(gw):
    for host in ("0.0.0.0", "192.168.1.5", ""):
        with pytest.raises(ValueError):
            make_server(gw.gw, 0, host)


def post(port, body, token=None, ctype="application/json", path="/command"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    h = {"Content-Type": ctype}
    if token: h["Authorization"] = "Bearer " + token
    c.request("POST", path, body if isinstance(body, bytes) else json.dumps(body).encode(), h)
    r = c.getresponse(); return r.status, json.loads(r.read())["reply"]


def test_real_loopback_server(gw):
    srv = make_server(gw.gw, 0); port = srv.server_address[1]; serve_in_thread(srv)
    try:
        assert srv.server_address[0] == "127.0.0.1"
        assert post(port, {"text": "status"}, gw.tok)[0] == 200
        assert post(port, {"text": "status"})[0] == 401
        assert post(port, {"text": "open notepad"}, gw.tok)[0] == 403
        assert post(port, b"not json", gw.tok)[0] == 400
        assert post(port, {"text": "status"}, gw.tok, ctype="text/plain")[0] == 400
        assert post(port, b"x" * 5000, gw.tok)[0] == 400
        assert post(port, {"text": "status"}, gw.tok, path="/other")[0] == 404
        c = http.client.HTTPConnection("127.0.0.1", port); c.request("GET", "/command")
        assert c.getresponse().status == 405
    finally:
        srv.shutdown(); srv.server_close()


def test_shipped_config_is_off():
    import yaml
    from pathlib import Path
    cfg = yaml.safe_load((Path(__file__).resolve().parent.parent / "config" / "remote.yaml").read_text())
    assert cfg["enabled"] is False
