"""GUI smoke tests (offscreen). Run: pytest tests/test_gui.py"""

import os
import threading

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

pytest.importorskip("PySide6")

from core.app_context import build_context  # noqa: E402
from core.types import ActionRequest, Decision, Origin, Outcome, Tier  # noqa: E402
from security.partitions import BlockedSet  # noqa: E402


@pytest.fixture()
def win(qtbot, tmp_path):
    import shutil
    from pathlib import Path

    base = Path(__file__).resolve().parent.parent
    (tmp_path / "config").mkdir()
    shutil.copy(base / "config" / "folders.yaml", tmp_path / "config" / "folders.yaml")
    ctx = build_context(tmp_path, BlockedSet(query_ok=True))
    from interface.main_window import MainWindow
    w = MainWindow(ctx)
    qtbot.addWidget(w)
    w.show()
    yield w
    w.close()


def test_startup_greeting_and_mic_off(win):
    html = win.chat.toPlainText()
    assert "Sentinex is online" in html and "Microphone is off" in html
    assert not win.listen_btn.isEnabled()
    assert "MIC OFF" in win.mic_pill.text()
    assert win.ctx.settings.auto_enable_mic is False


def test_snapshot_updates_bars(win, qtbot):
    qtbot.waitUntil(lambda: win._last_snapshot is not None, timeout=5000)
    assert "GB" in win.bars["RAM"][1].text()


def test_estop_and_reset(win, qtbot, monkeypatch):
    win.estop_btn.click()
    qtbot.waitUntil(lambda: win.banner.isVisible(), timeout=2000)
    assert win.ctx.control.stopped and "STOPPED" in win.state_pill.text()
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    win.start_btn.click()
    qtbot.waitUntil(lambda: not win.banner.isVisible(), timeout=2000)
    assert not win.ctx.control.stopped


def test_pause_resume(win, qtbot):
    win.pause_btn.click()
    qtbot.waitUntil(lambda: "PAUSED" in win.state_pill.text(), timeout=2000)
    win.start_btn.click()
    qtbot.waitUntil(lambda: "READY" in win.state_pill.text(), timeout=2000)


def test_approval_panel_round_trip(win, qtbot):
    result = {}
    a = ActionRequest(tool="demo.noop", origin=Origin.LOCAL_UI)
    d = Decision(outcome=Outcome.CONFIRM, tier=Tier.CONFIRM, rule_id="t", explanation="test")
    t = threading.Thread(target=lambda: result.setdefault("ok", win.ctx.confirmations.request(a, d, "test", 10)))
    t.start()
    qtbot.waitUntil(lambda: win.confirm_list.count() == 1, timeout=3000)
    pid = next(iter(win._confirm_widgets))
    win.ctx.confirmations.answer(pid, True)
    t.join(3)
    qtbot.waitUntil(lambda: win.confirm_list.count() == 0, timeout=3000)
    assert result["ok"] is True


def test_estop_denies_pending_approval(win, qtbot):
    result = {}
    a = ActionRequest(tool="demo.noop", origin=Origin.REMOTE)
    d = Decision(outcome=Outcome.CONFIRM, tier=Tier.CONFIRM, rule_id="t", explanation="test")
    t = threading.Thread(target=lambda: result.setdefault("ok", win.ctx.confirmations.request(a, d, "x", 10)))
    t.start()
    qtbot.waitUntil(lambda: win.confirm_list.count() == 1, timeout=3000)
    win.estop_btn.click()
    t.join(3)
    assert result["ok"] is False


def test_local_commands(win):
    win.input.setText("help"); win._send()
    assert "Phase 1 commands" in win.chat.toPlainText()
    win.input.setText("open my bank"); win._send()
    assert "Phase 3" in win.chat.toPlainText()


def test_storage_tab_empty_then_shows_saved_report(win):
    from monitoring.storage_scan import RootReport, save_report
    assert "No storage report yet" in win.storage_view.toPlainText()
    rep = RootReport(root="D:\\", total_gb=1.5, files=42, dirs=3, denied_dirs=0, skipped_links=0, errors=0,
                     top_children_gb={"projects": 1.2}, largest_files=[], by_extension_gb={},
                     cache_like_gb=0.1, seconds=0.1)
    save_report([rep], win.ctx.data_dir / "exports")
    win._refresh_storage()
    text = win.storage_view.toPlainText()
    assert "D:\\" in text and "42 files" in text and "projects: 1.2 GB" in text


def test_audit_chain_intact_after_session(win):
    win.estop_btn.click()
    ok, n = win.ctx.audit.verify()
    assert ok and n >= 2
