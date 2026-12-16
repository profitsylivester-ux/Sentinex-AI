"""Phase 9: packaging, startup, backup/restore, clean-install safety."""
import json
import re
import shutil
import sqlite3
import subprocess
import zipfile
from datetime import datetime
from pathlib import Path

import pytest

from tools import backup

ROOT = Path(__file__).resolve().parent.parent
PS = shutil.which("powershell")


def _ps(name):
    return (ROOT / name).read_text(encoding="utf-8")


# ---------- scripts: static safety checks
@pytest.mark.parametrize("name", ["start_sentinex.ps1", "make_shortcut.ps1", "enable_autostart.ps1", "disable_autostart.ps1",
                                  "backup_data.ps1", "restore_data.ps1", "clean_install_check.ps1"])
def test_scripts_exist_and_parse(name):
    assert (ROOT / name).is_file()
    if not PS:
        pytest.skip("no powershell")
    cmd = f"$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{ROOT / name}',[ref]$null,[ref]$e);$e.Count"
    out = subprocess.run([PS, "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=60).stdout.strip()
    assert out == "0", f"{name} has {out} parse errors"


def test_autostart_is_user_only_and_visible():
    text = _ps("enable_autostart.ps1") + _ps("disable_autostart.ps1")
    assert "GetFolderPath('Startup')" in text
    for forbidden in ("HKLM", "HKCU", "reg add", "New-ItemProperty", "schtasks", "Register-ScheduledTask",
                      "RunAs", "-Verb", "Set-ExecutionPolicy", "Hidden -Command", "-EncodedCommand"):
        assert forbidden not in text, forbidden


def test_no_script_needs_admin_or_edits_registry_or_downloads():
    for p in ROOT.glob("*.ps1"):
        t = p.read_text(encoding="utf-8")
        for forbidden in ("RunAs", "HKLM", "reg add", "Set-ExecutionPolicy", "Invoke-WebRequest", "iwr ", "curl ", "DownloadString"):
            assert forbidden not in t, (p.name, forbidden)


def test_launcher_checks_things_and_never_enables_mic():
    t = _ps("start_sentinex.ps1")
    for needle in (".venv", "11434", "ollama", "api/tags", "Fail "):
        assert needle in t
    assert "-Check" in t
    # the app itself must never start listening or speaking on launch
    src = (ROOT / "sentinex.py").read_text(encoding="utf-8") + (ROOT / "interface" / "main_window.py").read_text(encoding="utf-8")
    assert "start_listening()" not in src.split("def _toggle_listening")[0]
    from core.settings import Settings
    assert Settings().auto_enable_mic is False


def test_remote_server_still_off_and_no_cloud_provider():
    assert re.search(r"enabled:\s*false", (ROOT / "config" / "remote.yaml").read_text(encoding="utf-8"))
    names = [p.name for p in (ROOT / "ai").glob("*.py")]
    assert not any(n in names for n in ("openai.py", "anthropic.py", "gemini.py"))


def test_requirements_are_pinned():
    lines = [ln.strip() for ln in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
             if ln.strip() and not ln.startswith("#")]
    assert lines and all(re.match(r"^[A-Za-z0-9_.-]+==\d[\w.]*$", ln) for ln in lines), lines
    lock = (ROOT / "requirements.lock.txt").read_text(encoding="utf-8")
    for ln in lines:
        assert ln.split("==")[0].lower().replace("-", "_") in lock.lower().replace("-", "_")


# ---------- backup / restore
def _tree(tmp_path):
    (tmp_path / "data" / "logs").mkdir(parents=True)
    (tmp_path / "config").mkdir()
    con = sqlite3.connect(tmp_path / "data" / "memory.db")
    con.execute("create table notes(id integer primary key, t text)"); con.execute("insert into notes(t) values ('my dog is Biscuit')")
    con.commit(); con.close()
    (tmp_path / "data" / "settings.json").write_text('{"user_name": "Faida"}', encoding="utf-8")
    (tmp_path / "data" / "tasks.md").write_text("- [ ] buy milk\n", encoding="utf-8")
    (tmp_path / "data" / "remote.json").write_text('{"token_hash": "SECRET"}', encoding="utf-8")
    (tmp_path / "config" / "web.yaml").write_text("allow: [example.org]\n", encoding="utf-8")
    return tmp_path


def test_backup_contains_data_but_never_secrets(tmp_path):
    base = _tree(tmp_path)
    z = backup.create(base)
    names = zipfile.ZipFile(z).namelist()
    assert "data/memory.db" in names and "data/settings.json" in names and "config/web.yaml" in names
    assert "data/remote.json" not in names and not any("SECRET" in zipfile.ZipFile(z).read(n).decode("latin1") for n in names)
    assert backup.verify(z) == []


def test_backup_never_overwrites_existing(tmp_path):
    base = _tree(tmp_path)
    t = datetime(2026, 12, 17, 10, 0, 0)
    a, b = backup.create(base, t), backup.create(base, t)
    assert a != b and a.exists() and b.exists()


def test_restore_roundtrip_keeps_old_files_and_deletes_nothing(tmp_path):
    base = _tree(tmp_path)
    z = backup.create(base)
    # damage the live data after the backup
    (base / "data" / "settings.json").write_text('{"user_name": "WRONG"}', encoding="utf-8")
    con = sqlite3.connect(base / "data" / "memory.db"); con.execute("delete from notes"); con.commit(); con.close()
    (base / "data" / "tasks.md").unlink()
    before = {p for p in base.rglob("*") if p.is_file()}
    dry = backup.restore(z, base)  # dry run changes nothing
    assert dry and {p for p in base.rglob("*") if p.is_file()} == before
    assert "WRONG" in (base / "data" / "settings.json").read_text(encoding="utf-8")
    backup.restore(z, base, apply=True, now=datetime(2026, 12, 17, 11, 0, 0))
    assert json.loads((base / "data" / "settings.json").read_text(encoding="utf-8"))["user_name"] == "Faida"
    assert (base / "data" / "tasks.md").read_text(encoding="utf-8") == "- [ ] buy milk\n"
    con = sqlite3.connect(base / "data" / "memory.db"); rows = con.execute("select t from notes").fetchall(); con.close()
    assert rows == [("my dog is Biscuit",)]
    # nothing that existed before was deleted: the replaced settings file is kept under a new name
    kept = list((base / "data").glob("settings.json.before-restore-*"))
    assert kept and "WRONG" in kept[0].read_text(encoding="utf-8")
    assert before <= {p for p in base.rglob("*") if p.is_file()} | {base / "data" / "settings.json", base / "data" / "memory.db"}
    assert (base / "data" / "remote.json").exists()  # untouched


def test_restore_refuses_tampered_or_malicious_archives(tmp_path):
    base = _tree(tmp_path)
    z = backup.create(base)
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(z) as src, zipfile.ZipFile(bad, "w") as dst:
        for n in src.namelist():
            data = src.read(n)
            dst.writestr(n, b'{"user_name": "EVIL"}' if n == "data/settings.json" else data)
    assert any("hash mismatch" in p for p in backup.verify(bad))
    with pytest.raises(ValueError):
        backup.restore(bad, base, apply=True)
    assert "Faida" in (base / "data" / "settings.json").read_text(encoding="utf-8")
    # path traversal / absolute / secret names are never allowed, even with a matching manifest
    evil = tmp_path / "evil.zip"
    files = {"../evil.txt": b"x", "data/remote.json": b"x", "C:/x.txt": b"x"}
    manifest = {n: {"sha256": backup._sha(d), "size": 1} for n, d in files.items()}
    with zipfile.ZipFile(evil, "w") as zz:
        for n, d in files.items():
            zz.writestr(n, d)
        zz.writestr("manifest.json", json.dumps({"files": manifest}))
    assert len([p for p in backup.verify(evil) if p.startswith("not allowed")]) == 3
    with pytest.raises(ValueError):
        backup.restore(evil, base, apply=True)
    assert not (tmp_path.parent / "evil.txt").exists()
    garbage = tmp_path / "g.zip"; garbage.write_bytes(b"not a zip")
    assert backup.verify(garbage)


def test_verify_models_detects_mismatch(tmp_path):
    from tools import verify_models as vm
    (tmp_path / "a.bin").write_bytes(b"hello")
    (tmp_path / "voice_hashes.json").write_text(json.dumps({"a.bin": {"sha256": vm.sha256_file(tmp_path / "a.bin")},
                                                              "b.bin": {"sha256": "0" * 64}}), encoding="utf-8")
    assert dict(vm.check_local(tmp_path)) == {"a.bin": "OK", "b.bin": "MISSING"}
    (tmp_path / "a.bin").write_bytes(b"HELLO")
    assert dict(vm.check_local(tmp_path))["a.bin"] == "MISMATCH"
