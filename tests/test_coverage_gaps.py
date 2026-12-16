"""Phase 8: tests for previously uncovered, security-relevant branches."""
import os, subprocess
from pathlib import Path

import pytest

from core.intent import format_result
from core.types import Outcome
from tests.test_actions import rig, act  # noqa: F401


@pytest.mark.parametrize("tool,data,expect", [
    ("list_folder", {"path": "D:\\x", "items": []}, "empty"),
    ("list_folder", {"path": "D:\\x", "items": [{"name": f"f{i}", "dir": i == 0, "size": 1} for i in range(30)]}, "and 5 more"),
    ("read_text_file", {"text": "a" * 2500, "truncated": False}, "[truncated]"),
    ("read_text_file", {"text": "hi", "truncated": False}, "hi"),
    ("find_files", {"matches": [], "capped": False}, "No matches."),
    ("find_files", {"matches": ["a", "b"], "capped": True}, "limit reached"),
    ("system_status", {"cpu_percent": 5.0, "ram_used_gb": 1, "ram_total_gb": 2, "free_gb": {"C:\\": 3}}, "CPU 5%"),
    ("fetch_page", {"url": "https://a.org", "title": "", "text": "x" * 2000}, "[shortened]"),
    ("write_text_file", {"chars": 3, "path": "D:\\a", "backup": "D:\\b"}, "backed up"),
    ("make_folder", {"path": "D:\\n"}, "Created folder"), ("open_app", {"app": "notepad"}, "Opened notepad"),
    ("remember", {"id": 4}, "note 4"), ("recall", {"notes": []}, "don't have any notes"),
    ("recall", {"notes": [{"id": 2, "text": "dog"}]}, "#2: dog"), ("forget", {"id": 2}, "Forgot note 2"),
    ("open_url", {"url": "https://a.org"}, "Opened"), ("cancel_reminder", {"id": 1}, "Cancelled"),
    ("list_tasks", {"tasks": []}, "No open tasks"), ("read_agenda", {"from": "2026-12-16", "to": "2026-12-22", "events": []}, "to 2026-12-22"),
])
def test_format_result_branches(tool, data, expect):
    assert expect in format_result(tool, True, data, None)


def test_format_result_error_and_denied():
    assert format_result("list_folder", False, {}, "Not a folder.") == "I couldn't do that. Not a folder."
    assert format_result("fetch_page", False, {}, "Denied: Only https:// addresses are allowed.") == "Denied: only https:// addresses are allowed."


@pytest.fixture
def d(rig):
    root = rig.base / "data" / "fs"; root.mkdir(parents=True)
    return rig, root


def test_read_file_edge_cases(d):
    rig, root = d
    (root / "bin.dat").write_bytes(b"ab\x00cd"); (root / "big.txt").write_text("x" * 500)
    assert "binary" in rig.ex.execute(act("read_text_file", path=str(root / "bin.dat"))).error
    r = rig.ex.execute(act("read_text_file", path=str(root / "big.txt"), max_bytes=100))
    assert r.ok and len(r.data["text"]) == 100 and r.data["truncated"]
    assert "Not a file" in rig.ex.execute(act("read_text_file", path=str(root))).error
    assert "Not a folder" in rig.ex.execute(act("list_folder", path=str(root / "big.txt"))).error
    assert not rig.ex.execute(act("read_text_file", path=str(root / "big.txt"), max_bytes=10**9)).ok  # over the cap -> bad args


def test_find_files_skips_denied_folders_and_junctions_and_caps(d):
    rig, root = d
    (root / "a").mkdir(); (root / "a" / "hit.txt").write_text("1"); (root / "hit2.txt").write_text("2")
    (root / "sub").mkdir(); (root / "sub" / "hit3.txt").write_text("3")  # (deny_paths are absolute, so no denied folder under tmp)
    r = rig.ex.execute(act("find_files", root=str(root), pattern="hit*.txt"))
    assert r.ok and {Path(m).name for m in r.data["matches"]} == {"hit.txt", "hit2.txt", "hit3.txt"}
    if os.name == "nt":
        link = root / "jn"
        if subprocess.run(["cmd", "/c", "mklink", "/J", str(link), r"C:\Windows"], capture_output=True).returncode == 0:
            try:
                r = rig.ex.execute(act("find_files", root=str(root), pattern="win.ini"))
                assert r.ok and r.data["matches"] == []     # junction is never followed
            finally:
                os.rmdir(link)


def test_find_files_result_cap(d):
    rig, root = d
    for i in range(60): (root / f"m{i}.txt").write_text("x")
    r = rig.ex.execute(act("find_files", root=str(root), pattern="m*.txt"))
    assert len(r.data["matches"]) == 50 and r.data["capped"]


def test_path_guard_resolve_edge_cases(monkeypatch):
    from security.partitions import BlockedSet
    from security.path_guard import FolderPolicy, PathGuard
    g = PathGuard(FolderPolicy.load(Path(__file__).resolve().parent.parent / "config" / "folders.yaml"), BlockedSet(query_ok=True))
    for bad in ("D:\\a\\CON\\x", "D:\\a\\nul.txt", "D:\\a\\com1.log", "D:\\a:b\\c", "D:\\a\\b.txt:hidden", "D:", "D:rel", "  ", "\x00"):
        assert g.resolve(bad) is None, bad
    monkeypatch.setattr(os.path, "realpath", lambda p: (_ for _ in ()).throw(OSError("boom")))
    assert g.resolve("D:\\x") is None
    monkeypatch.setattr(os.path, "realpath", lambda p: "\\\\server\\share\\x")
    assert g.resolve("D:\\x") is None  # junction pointing at a network path
    monkeypatch.setattr(os.path, "realpath", lambda p: "\\\\?\\D:\\x\\y")
    assert g.resolve("D:\\x") == "D:\\x\\y"
