"""Phase 8 security audit: regression tests for each weakness found (see SECURITY_AUDIT.md)."""
import os, subprocess, shutil
from pathlib import Path

import pytest

from core.types import AccessMode, Outcome
from security.audit import AuditLog, redact
from security.partitions import BlockedSet
from security.path_guard import FolderPolicy, PathGuard
from web.guard import UrlGuard

BASE = Path(__file__).resolve().parent.parent
PG = PathGuard(FolderPolicy.load(BASE / "config" / "folders.yaml"), BlockedSet(query_ok=True))
R, W = AccessMode.READ, AccessMode.WRITE


@pytest.mark.parametrize("p", [
    r"D:\Sentinex\.env", r"D:\x\.env.local", r"D:\x\id_rsa", r"D:\x\id_ed25519.pub", r"D:\x\server.pem", r"D:\x\a.key",
    r"D:\x\wallet.pfx", r"D:\x\db.kdbx", r"D:\x\credentials.json", r"D:\x\google_credentials.json", r"D:\x\token.json",
    r"D:\Sentinex\data\remote.json", r"D:\x\.netrc", r"D:\x\.git-credentials", r"D:\x\.ENV", r"D:\x\id_rsa.", r"D:\x\secrets.yaml",
    r"C:\Users\Faida\Documents\id_rsa", r"C:\Users\Faida\Documents\x.pem"])
@pytest.mark.parametrize("mode", [R, W])
def test_secret_file_names_denied_everywhere(p, mode):
    assert PG.check(p, mode).outcome == Outcome.DENY, p


@pytest.mark.parametrize("p", [r"D:\Sentinex\data\logs\audit.jsonl", r"D:\Sentinex\data\memory.db", r"D:\Sentinex\data\reminders.db",
                               r"D:\Sentinex\data\tokens.db", r"D:\Sentinex\data\settings.json", r"D:\Sentinex\data\logs\..\logs\audit.jsonl"])
def test_sentinex_state_never_written_by_tools(p):
    assert PG.check(p, W).outcome == Outcome.DENY


def test_normal_files_unaffected():
    for p in (r"D:\Sentinex\data\notes.txt", r"D:\work\token_list.txt", r"D:\work\keyboard.md", r"D:\x\environment.txt"):
        assert PG.check(p, R).outcome == Outcome.ALLOW and PG.check(p, W).outcome in (Outcome.ALLOW, Outcome.CONFIRM), p
    assert PG.check(r"D:\Sentinex\data\logs\audit.jsonl", R).outcome == Outcome.ALLOW  # reading the log stays possible


@pytest.mark.parametrize("p", [
    r"C:\Users\Faida\..\..\Windows\win.ini", r"C:\Windows\.\win.ini", r"C:\Windows\\win.ini", r"c:/windows/win.ini",
    r"C:\Windows\win.ini::$DATA", r"\\?\C:\Windows\win.ini", r"\\localhost\C$\Windows\win.ini", "C:\\Windows\\win.ini\x00.txt",
    r"C:\Windows\System32\config\SAM", r"C:\PROGRA~1\x", r"..\..\Windows\win.ini", r"\Windows\win.ini", "C:Windows\\win.ini"])
def test_traversal_and_alias_forms_denied(p):
    assert PG.check(p, R).outcome == Outcome.DENY, p


@pytest.mark.skipif(os.name != "nt", reason="junctions are a Windows feature")
def test_junction_into_system_folder_is_resolved_and_denied(tmp_path):
    home = Path(r"C:\Users\Faida")
    link = home / "_sentinex_junction_test"
    try:
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), r"C:\Windows"], capture_output=True)
        if r.returncode != 0:
            pytest.skip("could not create junction")
        assert PG.check(str(link / "win.ini"), R).outcome == Outcome.DENY
        assert PG.check(str(link / "win.ini"), W).outcome == Outcome.DENY
    finally:
        if link.exists():
            os.rmdir(link)  # removes the junction only, never the target


G = UrlGuard(["wikipedia.org", "python.org"])


@pytest.mark.parametrize("url", [
    "https://evil.com\\.wikipedia.org/", "https://evil.com\\@en.wikipedia.org/", "https://en.wikipedia.org\\@evil.com/",
    "https://wikipedia.org%2eevil.com/", "https://evil.com%23.wikipedia.org/", "https://en.wikipedia.org /x",
    "https://en.wikipedia.org\t.evil.com/", "https://en.wikipedia.org\r\nHost: evil.com/", "https://wіkipedia.org/",
    "https://en.wikipedia.org/\x00", "https://-wikipedia.org/", "https://en..wikipedia.org/", "https://wikipedia.org._evil.com/",
    "https://\u2025wikipedia.org/", "https://en.wikipedia.org:443@evil.com/", "https://xn--wikipedi-.org/"])
def test_url_confusion_attacks_denied(url):
    assert not G.check(url).ok, url


def test_secrets_redacted_in_audit(tmp_path):
    a = AuditLog(tmp_path / "a.jsonl")
    a.record("x", detail={"api_key": "abc", "note": "key sk-abcdefghijklmnopqrstuvwxyz123456 here", "Authorization": "Bearer q",
                          "nested": {"password": "p", "ok": 1}})
    text = (tmp_path / "a.jsonl").read_text()
    assert "sk-abc" not in text and "Bearer q" not in text and '"p"' not in text and a.verify()[0]


def test_audit_detects_tampering(tmp_path):
    a = AuditLog(tmp_path / "a.jsonl")
    for i in range(3): a.record("e", detail={"i": i})
    lines = (tmp_path / "a.jsonl").read_text().splitlines()
    (tmp_path / "a.jsonl").write_text("\n".join([lines[0], lines[1].replace('"i": 1', '"i": 9'), lines[2]]) + "\n")
    assert not AuditLog(tmp_path / "a.jsonl").verify()[0]


def test_executor_never_logs_arguments(rig_fixture_free=None):
    # the audit entry written by ActionExecutor holds only tool name, rule and verified flag
    import inspect, core.executor as ex
    src = inspect.getsource(ex.ActionExecutor.execute)
    assert "action.args" in src and src.count("detail=") >= 3
    for line in src.splitlines():
        if "detail=" in line:
            assert "args" not in line and "content" not in line


def test_chat_model_output_is_never_parsed_as_commands():
    # parse_intent may only be called on user/remote text, never on provider output
    import re
    for f in ("core/orchestrator.py", "remote/gateway.py", "attention/service.py", "web/fetch.py"):
        src = (BASE / f).read_text(encoding="utf-8")
        for m in re.finditer(r"parse_intent\((.*?)\)", src):
            assert "comp" not in m.group(1) and "text" in m.group(1) or "req" in m.group(1), (f, m.group(0))


def test_remote_server_cannot_bind_beyond_loopback():
    from remote.server import make_server
    for h in ("0.0.0.0", "::", "192.168.1.5", "example.com", "127.0.0.1.evil.com"):
        with pytest.raises(ValueError):
            make_server(None, 0, h)


def test_remote_off_in_shipped_config():
    import yaml
    assert yaml.safe_load((BASE / "config" / "remote.yaml").read_text())["enabled"] is False
