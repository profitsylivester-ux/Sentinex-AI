import pytest
from pydantic import ValidationError

from core.bus import EventBus
from core.types import ActionRequest, Decision, Event, Origin, Outcome, Tier, UserRequest


def test_user_request_validates():
    r = UserRequest(text="hello", origin=Origin.LOCAL_UI)
    assert r.id and r.language == "en"
    with pytest.raises(ValidationError):
        UserRequest(text="", origin=Origin.LOCAL_UI)
    with pytest.raises(ValidationError):
        UserRequest(text="x", origin="hacker")


def test_models_are_frozen_and_strict():
    a = ActionRequest(tool="open_app", origin=Origin.REMOTE)
    with pytest.raises(ValidationError):
        a.tool = "delete"  # frozen
    with pytest.raises(ValidationError):
        Decision(outcome=Outcome.ALLOW, tier=Tier.READ_ONLY, rule_id="r", explanation="e", extra=1)


def test_bus_delivers_and_isolates_errors():
    bus = EventBus()
    got, star = [], []

    def boom(_):
        raise RuntimeError("bad handler")

    bus.subscribe("t", boom)
    bus.subscribe("t", got.append)
    bus.subscribe("*", star.append)
    n = bus.publish(Event(topic="t", payload=1))
    assert n == 2 and len(got) == 1 and len(star) == 1


def test_bus_unsubscribe():
    bus = EventBus()
    got = []
    sub = bus.subscribe("t", got.append)
    sub.cancel()
    bus.publish(Event(topic="t"))
    assert got == []


def test_settings_defaults_and_roundtrip(tmp_path):
    from core.settings import Settings, SettingsStore
    s = SettingsStore(tmp_path / "settings.json")
    d = s.load()
    assert d.auto_enable_mic is False and d.transcript_retention is False  # locked defaults
    s.save(d.model_copy(update={"language": "sw", "voice": "male"}), source="settings_dialog")
    assert s.load().language == "sw" and s.load().voice == "male"


def test_settings_corrupt_file_falls_back(tmp_path):
    from core.settings import SettingsStore
    p = tmp_path / "settings.json"
    p.write_text('{"auto_enable_mic": "maybe"', encoding="utf-8")
    assert SettingsStore(p).load().auto_enable_mic is False
    assert (tmp_path / "settings.invalid.json").exists()


# ---------- settings writes are logged, minimal and language-protected
def test_save_logs_changes_and_does_not_touch_file_when_unchanged(tmp_path, caplog):
    import logging
    from core.settings import Settings, SettingsStore
    st = SettingsStore(tmp_path / "settings.json")
    caplog.set_level(logging.INFO, logger="sentinex.settings")
    ch = st.save(Settings(user_name="Ann"), source="settings_dialog")
    assert {"key": "user_name", "from": "Faida", "to": "Ann"} in ch
    assert "settings written by settings_dialog" in caplog.text
    m = (tmp_path / "settings.json").stat().st_mtime_ns
    assert st.save(Settings(user_name="Ann"), source="startup") == []
    assert (tmp_path / "settings.json").stat().st_mtime_ns == m          # unchanged settings never rewrite the file


def test_only_the_settings_dialog_may_change_language(tmp_path, caplog):
    from core.settings import Settings, SettingsStore
    st = SettingsStore(tmp_path / "settings.json")
    st.save(Settings(language="en"), source="settings_dialog")
    for src in ("unknown", "startup", "restore", "test"):
        st.save(Settings(language="sw", user_name="Bo"), source=src)
        assert st.load().language == "en"                                 # blocked...
    assert st.load().user_name == "Bo"                                    # ...but other keys still saved
    assert "blocked language change" in caplog.text
    st.save(Settings(language="sw"), source="settings_dialog")
    assert st.load().language == "sw"                                     # the Save button works


def test_outside_edit_is_detected_with_key_old_new(tmp_path):
    import json
    from core.settings import Settings, SettingsStore
    st = SettingsStore(tmp_path / "settings.json")
    st.save(Settings(language="en"), source="settings_dialog")
    st.load()                                                             # remembers the file as Sentinex saw it
    d = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8")); d["language"] = "sw"
    (tmp_path / "settings.json").write_text(json.dumps(d), encoding="utf-8")   # e.g. Notepad or a restore
    st2 = SettingsStore(tmp_path / "settings.json"); st2.load()
    assert st2.external_changes == [{"key": "language", "from": "en", "to": "sw"}]


def test_save_is_only_called_from_the_settings_dialog_path():
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    hits = []
    for p in list(root.glob("*.py")) + [q for d in ("core", "interface", "voice", "tools", "ai", "memory", "attention", "web", "remote", "security", "productivity", "monitoring") for q in (root / d).rglob("*.py")]:
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"settings_store\.save\(|SettingsStore\(.*\)\.save\(", line):
                hits.append((p.name, 'source="settings_dialog"' in line))
    assert hits == [("main_window.py", True)], hits


def test_settings_dialog_combos_ignore_the_mouse_wheel(qtbot):
    pytest = __import__("pytest"); pytest.importorskip("PySide6")
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from core.settings import Settings
    from interface.settings_dialog import SettingsDialog
    d = SettingsDialog(Settings(language="en")); qtbot.addWidget(d)
    ev = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, -120), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    d.lang.wheelEvent(ev)
    assert d.lang.currentData() == "en" and not ev.isAccepted()
