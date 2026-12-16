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


def _voice_win(qtbot, win_ctx, win_timer):
    import numpy as np
    from interface.main_window import MainWindow
    from voice.audio_io import FRAME_SAMPLES, ArraySource
    from voice.service import VoiceService
    from voice.stt import FakeTranscriber
    from voice.tts import FakeSpeaker, GatedSpeaker
    from voice.vad import Endpointer
    loud = np.full(FRAME_SAMPLES, 1000, dtype=np.int16)
    audio = np.concatenate([np.zeros((3, FRAME_SAMPLES), np.int16).ravel(), np.tile(loud, 10),
                            np.zeros(FRAME_SAMPLES * 30, np.int16)])
    ctx = win_ctx
    win_timer.stop()
    svc = VoiceService(ctx.bus, ctx.control, lambda: ArraySource(audio),
                       Endpointer(lambda f: 1.0 if f.any() else 0.0),
                       FakeTranscriber("what time is it"), GatedSpeaker(FakeSpeaker()))
    w = MainWindow(ctx, svc)
    qtbot.addWidget(w)
    return w, svc


def test_voice_buttons_toggle_and_estop_turns_off(qtbot, win):
    w, svc = _voice_win(qtbot, win.ctx, win.timer)
    assert w.listen_btn.isEnabled() and not w.talk_btn.isEnabled()
    w.listen_btn.click()
    qtbot.waitUntil(lambda: w.talk_btn.isEnabled(), timeout=2000)
    assert "Disable" in w.listen_btn.text() and "IDLE" in w.voice_pill.text()
    w.ctx.control.emergency_stop()
    qtbot.waitUntil(lambda: not w.talk_btn.isEnabled(), timeout=2000)
    assert "MIC OFF" in w.mic_pill.text() and "MUTED" in w.voice_pill.text()
    w.close()


def test_push_to_talk_shows_transcript_and_returns_to_idle(qtbot, win):
    w, svc = _voice_win(qtbot, win.ctx, win.timer)
    w.listen_btn.click()
    qtbot.waitUntil(lambda: w.talk_btn.isEnabled(), timeout=2000)
    w.talk_btn.click()
    qtbot.waitUntil(lambda: "what time is it" in w.chat.toPlainText(), timeout=3000)
    qtbot.waitUntil(lambda: svc.state.value == "IDLE", timeout=2000)
    w.close()


def test_typed_free_text_gets_brain_reply(qtbot, win):
    from ai.provider import FakeProvider
    from ai.router import Router
    from core.orchestrator import Orchestrator
    from interface.main_window import MainWindow
    win.timer.stop()
    Orchestrator(win.ctx.bus, win.ctx.control, Router([FakeProvider(reply="forty-two")]))
    w = MainWindow(win.ctx, None, brain=True)
    qtbot.addWidget(w)
    w.timer.stop(); w._closing = True
    w.input.setText("what is the answer?"); w._send()
    qtbot.waitUntil(lambda: "forty-two" in w.chat.toPlainText(), timeout=3000)
    w.timer.stop()


def test_pending_approval_switches_to_permissions_tab_and_clears(win, qtbot):
    a = ActionRequest(tool="forget", origin=Origin.LOCAL_UI)
    d = Decision(outcome=Outcome.CONFIRM, tier=Tier.CONFIRM, rule_id="t", explanation="test")
    result = {}
    t = threading.Thread(target=lambda: result.setdefault("ok", win.ctx.confirmations.request(a, d, "x", 10)))
    t.start()
    qtbot.waitUntil(lambda: win.confirm_list.count() == 1, timeout=3000)
    assert win.tabs.currentWidget() is win.perm_tab
    assert win.tabs.tabText(win.tabs.indexOf(win.perm_tab)) == "Permissions (1)"
    assert "Open the Permissions tab" in win.chat.toPlainText()
    win.ctx.confirmations.answer(win.ctx.confirmations.pending()[0].id, True)
    t.join(3)
    qtbot.waitUntil(lambda: win.confirm_list.count() == 0, timeout=3000)
    assert result["ok"] is True
    assert win.tabs.tabText(win.tabs.indexOf(win.perm_tab)) == "Permissions"


def test_untrusted_text_in_chat_is_never_rendered_as_markup(win):
    win._say("Sentinex", "<img src='http://evil.example/x.png'> <a href='http://evil.example'>click</a> <b>bold</b> & more")
    win._say("<i>Eve</i>", "hi")
    h = win.chat.toHtml()
    assert "<img" not in h and "<a href" not in h
    plain = win.chat.toPlainText()
    assert "<img src=" in plain and "<i>Eve</i>" in plain   # shown literally, not interpreted
    assert not win.chat.document().toHtml().count("<img")


def test_voice_reply_speaks_the_speech_text_not_the_chat_text(win):
    spoken = []

    class V:
        def speak(self, text, lang=None): spoken.append(text); return True
        def finish_turn(self): pass
        def shutdown(self, why=None): pass
    win.voice = V()
    win._submit = lambda fn: fn()
    win._on_reply({"text": "[open] Buy milk\n[open] Finish", "speech": "You have 2 open tasks: Buy milk, and Finish.",
                   "origin": Origin.VOICE.value, "language": "en"})
    assert spoken == ["You have 2 open tasks: Buy milk, and Finish."]
    assert "[open] Buy milk" in win.chat.toPlainText()           # chat shows the raw text, unchanged
    win._on_reply({"text": "plain", "origin": Origin.VOICE.value, "language": "en"})  # no speech key: falls back to text
    assert spoken[-1] == "plain"


def test_my_tasks_by_voice_end_to_end_speaks_the_sentence(qtbot, tmp_path):
    """Real route: fake microphone -> VoiceService -> request -> Orchestrator -> ListTasks -> reply event ->
    MainWindow -> VoiceService.speak -> speaker. Asserts the text that reaches the speaker."""
    import shutil
    from pathlib import Path

    from ai.provider import FakeProvider
    from ai.router import Router
    from core.executor import ActionExecutor
    from core.orchestrator import Orchestrator
    from core.tools import ToolRegistry
    from interface.main_window import MainWindow
    from security.policy import PolicyEngine
    from tools.productivity_tools import ListTasks
    from voice.audio_io import FRAME_SAMPLES, ArraySource
    from voice.service import VoiceService
    from voice.stt import FakeTranscriber
    from voice.tts import FakeSpeaker, GatedSpeaker
    from voice.vad import Endpointer
    import numpy as np

    base = Path(__file__).resolve().parent.parent
    (tmp_path / "config").mkdir()
    shutil.copy(base / "config" / "folders.yaml", tmp_path / "config" / "folders.yaml")
    ctx = build_context(tmp_path, BlockedSet(query_ok=True))
    tasks = tmp_path / "data" / "tasks.md"
    tasks.parent.mkdir(exist_ok=True)
    tasks.write_text("- [ ] Buy milk\n- [ ] Finish Sentinex tests\n", encoding="utf-8")
    reg = ToolRegistry(); reg.register(ListTasks(str(tasks)))
    ex = ActionExecutor(ctx.bus, ctx.control, reg, PolicyEngine(reg, ctx.guard), ctx.confirmations, ctx.audit)
    Orchestrator(ctx.bus, ctx.control, Router([FakeProvider()]), None, ctx.pool, actions=ex)

    loud = np.full(FRAME_SAMPLES, 1000, dtype=np.int16); quiet = np.zeros(FRAME_SAMPLES, dtype=np.int16)
    audio = np.concatenate([quiet] * 3 + [loud] * 10 + [quiet] * 30)
    inner = FakeSpeaker()
    voice = VoiceService(ctx.bus, ctx.control, lambda: ArraySource(audio), Endpointer(lambda f: 1.0 if f.any() else 0.0),
                         FakeTranscriber("My tasks."), GatedSpeaker(inner), language="sw")  # same as the live settings.json
    win = MainWindow(ctx, voice, brain=True)
    qtbot.addWidget(win); win.show()
    assert voice.start_listening()
    assert voice.begin_capture(blocking=True)
    qtbot.waitUntil(lambda: bool(inner.said), timeout=8000)
    assert inner.said[0][0] == "You have 2 open tasks: Buy milk, and Finish Sentinex tests."
    assert "[open] Buy milk" in win.chat.toPlainText()          # chat keeps the raw lines
    shown = [win.activity.item(i).text() for i in range(win.activity.count())]
    assert any("Speaking: You have 2 open tasks: Buy milk, and Finish Sentinex tests." in x for x in shown)
    win.close()
