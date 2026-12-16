import threading, time
from pathlib import Path

import pytest

from core.intent import parse_intent
from core.types import Origin, Outcome, UserRequest
from tests.test_actions import rig, act  # noqa: F401
from tools.write_tools import MakeFolder, OpenApp, WriteTextFile


@pytest.fixture
def w(rig):
    rig.launched = []
    for t in (WriteTextFile(rig.base / "data" / "backups"), MakeFolder(), OpenApp(rig.launched.append)):
        rig.reg.register(t)
    (rig.base / "data").mkdir(exist_ok=True)
    return rig


def approve_later(rig):
    def go():
        for _ in range(150):
            p = rig.confirmations.pending()
            if p: rig.confirmations.answer(p[0].id, True); return
            time.sleep(0.02)
    th = threading.Thread(target=go); th.start(); return th


def test_new_file_is_created_and_verified_without_confirmation(w):
    f = w.base / "data" / "a.txt"
    assert w.pol.evaluate(act("write_text_file", path=str(f), content="hi")).outcome == Outcome.ALLOW
    r = w.ex.execute(act("write_text_file", path=str(f), content="hi"))
    assert r.ok and r.verified and f.read_text() == "hi"


def test_existing_file_not_overwritten_by_default(w):
    f = w.base / "data" / "b.txt"; f.write_text("old")
    r = w.ex.execute(act("write_text_file", path=str(f), content="new"))
    assert not r.ok and "already exists" in r.error and f.read_text() == "old"


def test_overwrite_needs_confirmation_and_makes_backup(w):
    f = w.base / "data" / "c.txt"; f.write_text("old")
    a = act("write_text_file", path=str(f), content="new", overwrite=True)
    assert w.pol.evaluate(a).outcome == Outcome.CONFIRM
    assert not w.ex.execute(a).ok and f.read_text() == "old"  # nobody approved -> timeout deny
    th = approve_later(w); r = w.ex.execute(a); th.join()
    assert r.ok and f.read_text() == "new"
    baks = list((w.base / "data" / "backups").glob("*_c.txt"))
    assert len(baks) == 1 and baks[0].read_text() == "old"


def test_write_denied_in_protected_places(w):
    for bad in ("C:\\Windows\\x.txt", "\\\\server\\s\\x.txt", "C:\\Users\\Faida\\.ssh\\k.txt"):
        assert w.pol.evaluate(act("write_text_file", path=bad, content="x")).outcome == Outcome.DENY
    # Sentinex's own code needs confirmation, never free
    assert w.pol.evaluate(act("write_text_file", path="D:\\Sentinex\\core\\x.py", content="x")).outcome == Outcome.CONFIRM
    # under the user profile on C: needs confirmation
    assert w.pol.evaluate(act("write_text_file", path="C:\\Users\\Faida\\note.txt", content="x")).outcome == Outcome.CONFIRM


def test_missing_parent_folder_reported(w):
    r = w.ex.execute(act("write_text_file", path=str(w.base / "data" / "nope" / "x.txt"), content="x"))
    assert not r.ok and "does not exist" in r.error


def test_make_folder(w):
    d = w.base / "data" / "newdir" / "sub"
    r = w.ex.execute(act("make_folder", path=str(d)))
    assert r.ok and r.verified and d.is_dir()
    assert not w.ex.execute(act("make_folder", path=str(d))).ok


def test_open_app_allowlist_only_no_shell(w):
    assert w.ex.execute(act("open_app", name="Notepad")).ok and w.launched == [["notepad.exe"]]
    r = w.ex.execute(act("open_app", name="powershell"))
    assert not r.ok and len(w.launched) == 1
    assert not w.ex.execute(act("open_app", name="notepad & calc")).ok


@pytest.mark.parametrize("text,tool,args", [
    ('create file D:\\x\\a.txt with hello there', "write_text_file", {"path": "D:\\x\\a.txt", "content": "hello there"}),
    ('replace file "D:\\my dir\\a.txt" with new text', "write_text_file", {"path": "D:\\my dir\\a.txt", "content": "new text", "overwrite": True}),
    ("create folder D:\\work\\new", "make_folder", {"path": "D:\\work\\new"}),
    ("open notepad", "open_app", {"name": "notepad"}),
    ("open file explorer", "open_app", {"name": "explorer"}),
])
def test_write_intents(text, tool, args):
    a = parse_intent(UserRequest(text=text, origin=Origin.LOCAL_UI))
    assert a.tool == tool and a.args == args


def test_dangerous_phrases_are_not_actions():
    for t in ("delete D:\\x", "open powershell", "format D:", "run rm -rf D:\\"):
        assert parse_intent(UserRequest(text=t, origin=Origin.LOCAL_UI)) is None
