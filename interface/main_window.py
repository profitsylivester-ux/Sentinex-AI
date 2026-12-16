"""Sentinex main dashboard."""

from __future__ import annotations

import html
import platform
import sys
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QPushButton,
                               QSplitter, QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

from core.app_context import AppContext
from core.bus import Topics
from core.types import ActionRequest, Decision, Event, Origin, Outcome, Tier, UserRequest
from interface import theme
from interface.bridge import BusBridge
from interface.settings_dialog import SettingsDialog
from interface.visualizer import VoiceVisualizer
from monitoring import storage_scan
from monitoring.system_monitor import Snapshot, snapshot
from security.confirmations import TOPIC_PENDING, TOPIC_RESOLVED


def panel(title: str) -> tuple[QFrame, QVBoxLayout]:
    f = QFrame(); f.setObjectName("panel")
    lay = QVBoxLayout(f); lay.setContentsMargins(14, 12, 14, 12); lay.setSpacing(8)
    t = QLabel(title.upper()); t.setObjectName("panelTitle")
    lay.addWidget(t)
    return f, lay


def pill(text: str) -> QLabel:
    l = QLabel(text); l.setObjectName("pill"); return l


class MainWindow(QMainWindow):
    scan_done = Signal(object)

    def __init__(self, ctx: AppContext, voice=None, brain: bool = False) -> None:
        super().__init__()
        self.ctx = ctx
        self.voice = voice  # VoiceService or None (voice unavailable)
        self.brain = brain  # True when an Orchestrator is listening for requests
        self.setWindowTitle("Sentinex")
        self.resize(1360, 840)
        self.setStyleSheet(theme.QSS)
        self.bridge = BusBridge(ctx.bus)
        self.bridge.event.connect(self._on_event)
        self.scan_done.connect(self._on_scan_done)
        self._snapshot_busy = False
        self._closing = False
        self._confirm_widgets: dict[str, QListWidgetItem] = {}

        root = QWidget(); self.setCentralWidget(root)
        outer = QVBoxLayout(root); outer.setContentsMargins(16, 14, 16, 14); outer.setSpacing(12)
        outer.addLayout(self._build_header())
        self.banner = QLabel("EMERGENCY STOP ACTIVE — all actions halted. Click Start to reset.")
        self.banner.setStyleSheet(f"background:#3A0E12;border:1px solid {theme.DANGER};border-radius:8px;padding:8px;color:#FFD7D7;font-weight:600")
        self.banner.hide(); outer.addWidget(self.banner)

        split = QSplitter(Qt.Horizontal); split.setHandleWidth(10)
        split.addWidget(self._build_conversation())
        split.addWidget(self._build_side())
        split.setStretchFactor(0, 3); split.setStretchFactor(1, 2)
        outer.addWidget(split, 1)

        self.timer = QTimer(self); self.timer.timeout.connect(self._request_snapshot); self.timer.start(2000)
        QTimer.singleShot(50, self._request_snapshot)
        ctx.audit.record("app_start", detail={"python": platform.python_version()})
        self._greet()

    # ---------- header
    def _build_header(self) -> QHBoxLayout:
        h = QHBoxLayout()
        col = QVBoxLayout(); col.setSpacing(0)
        t = QLabel("SENTINEX"); t.setObjectName("title")
        s = QLabel("PERSONAL AI ASSISTANT  ·  LOCAL-FIRST  ·  PHASE 1"); s.setObjectName("subtitle")
        col.addWidget(t); col.addWidget(s)
        h.addLayout(col); h.addStretch(1)
        self.mic_pill = pill("●  MIC OFF"); self.voice_pill = pill("🔇  VOICE MUTED"); self.state_pill = pill("●  READY")
        self._set_pill(self.mic_pill, theme.MUTED); self._set_pill(self.state_pill, theme.OK); self._set_pill(self.voice_pill, theme.MUTED)
        for p in (self.mic_pill, self.voice_pill, self.state_pill):
            h.addWidget(p)
        h.addSpacing(10)
        self.listen_btn = QPushButton("Enable Listening"); self.listen_btn.setObjectName("primary")
        self.listen_btn.setEnabled(self.voice is not None)
        self.listen_btn.setToolTip("Turn voice on. The microphone only opens while you press Talk." if self.voice
                                   else "Voice models not found under models\\. The microphone stays off.")
        self.talk_btn = QPushButton("Talk"); self.talk_btn.setEnabled(False)
        self.talk_btn.setToolTip("Push to talk: opens the microphone for one sentence")
        if self.voice:
            self.listen_btn.clicked.connect(self._toggle_listening); self.talk_btn.clicked.connect(self._talk)
        self.start_btn = QPushButton("Start"); self.pause_btn = QPushButton("Pause")
        self.settings_btn = QPushButton("Settings")
        self.estop_btn = QPushButton("EMERGENCY STOP"); self.estop_btn.setObjectName("estop")
        self.estop_btn.setShortcut("Ctrl+Shift+X"); self.estop_btn.setToolTip("Stop everything now (Ctrl+Shift+X)")
        self.start_btn.clicked.connect(self._start); self.pause_btn.clicked.connect(self._pause)
        self.estop_btn.clicked.connect(self._estop); self.settings_btn.clicked.connect(self._open_settings)
        for b in (self.listen_btn, self.talk_btn, self.start_btn, self.pause_btn, self.settings_btn, self.estop_btn):
            h.addWidget(b)
        return h

    @staticmethod
    def _set_pill(p: QLabel, color: str) -> None:
        p.setStyleSheet(f"color:{color};")

    # ---------- conversation
    def _build_conversation(self) -> QFrame:
        f, lay = panel("Conversation")
        self.viz = VoiceVisualizer(); lay.addWidget(self.viz)
        self.chat = QTextBrowser(); self.chat.setOpenExternalLinks(False)
        lay.addWidget(self.chat, 1)
        row = QHBoxLayout()
        self.input = QLineEdit(); self.input.setPlaceholderText("Type a message… (try: status, scan storage, help)")
        self.input.returnPressed.connect(self._send)
        send = QPushButton("Send"); send.setObjectName("primary"); send.clicked.connect(self._send)
        row.addWidget(self.input, 1); row.addWidget(send)
        lay.addLayout(row)
        return f

    def _say(self, who: str, text: str) -> None:
        color = theme.CYAN if who == "Sentinex" else theme.TEXT
        ts = datetime.now().strftime("%H:%M")
        safe = html.escape(text, quote=True).replace("\n", "<br>")  # page/task/reminder text is untrusted: never markup
        who = html.escape(who)
        self.chat.append(f"<p style='margin:6px 0'><span style='color:{theme.MUTED};font-size:8pt'>{ts}</span>&nbsp; "
                         f"<b style='color:{color}'>{who}</b><br>{safe}</p>")

    def _greet(self) -> None:
        hr = datetime.now().hour
        part = "morning" if hr < 12 else "afternoon" if hr < 17 else "evening"
        name = self.ctx.settings.user_name
        self._say("Sentinex", f"Good {part}, {name}. Sentinex is online.\n"
                  "Microphone is off. Spoken output stays muted until you enable listening.")

    def _send(self) -> None:
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self._say(self.ctx.settings.user_name, text)
        self.ctx.audit.record("user_message", origin=Origin.LOCAL_UI.value, detail={"chars": len(text)})
        cmd = text.lower().strip(" .!?")
        if cmd in ("status", "system status", "stats"):
            s = self._last_snapshot
            if s:
                disks = ", ".join(f"{d.drive} {d.free_gb} GB free" for d in s.disks)
                self._say("Sentinex", f"CPU {s.cpu_percent:.0f}%, RAM {s.ram_used_gb}/{s.ram_total_gb} GB, {disks}. "
                          f"Ollama {'running' if s.ollama_up else 'not reachable'}.")
        elif cmd in ("scan storage", "storage scan", "scan"):
            self._run_scan()
        elif cmd == "help":
            self._say("Sentinex", "Phase 1 commands: status, scan storage, help.\n"
                      "Reasoning (AI) arrives in Phase 3, voice in Phase 2.")
        elif self.brain:
            self.ctx.bus.publish(Event(topic=Topics.REQUEST_RECEIVED, source_module="interface",
                                       payload=UserRequest(text=text, origin=Origin.LOCAL_UI,
                                                           language=self.ctx.settings.language)))
        else:
            self._say("Sentinex", "No language model is connected.\nTry: status, scan storage, help.")

    # ---------- side panels
    def _build_side(self) -> QWidget:
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(12)
        perf, pl = panel("System performance")
        grid = QGridLayout(); grid.setHorizontalSpacing(10); grid.setVerticalSpacing(6)
        self.bars: dict[str, tuple[QProgressBar, QLabel]] = {}
        for r, key in enumerate(("CPU", "RAM", "C:", "D:")):
            name = QLabel(key); name.setObjectName("muted")
            bar = QProgressBar(); bar.setRange(0, 100); bar.setTextVisible(False)
            val = QLabel("…"); val.setMinimumWidth(150); val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(name, r, 0); grid.addWidget(bar, r, 1); grid.addWidget(val, r, 2)
            self.bars[key] = (bar, val)
        pl.addLayout(grid)
        self.ollama_lbl = QLabel("Ollama: …"); self.ollama_lbl.setObjectName("muted")
        pl.addWidget(self.ollama_lbl)
        v.addWidget(perf)

        tabs_frame, tl = panel("Control center")
        self.tabs = QTabWidget()
        self.activity = QListWidget(); self.tabs.addTab(self.activity, "Activity")
        self.tabs.addTab(self._build_storage(), "Storage")
        self.perm_tab = self._build_permissions()
        self.tabs.addTab(self.perm_tab, "Permissions")
        self.tabs.addTab(self._build_memory(), "Memory")
        self.tabs.addTab(self._build_diagnostics(), "Diagnostics")
        tl.addWidget(self.tabs)
        v.addWidget(tabs_frame, 1)
        return w

    def _build_storage(self) -> QWidget:
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 6, 0, 0)
        self.storage_view = QTextBrowser(); v.addWidget(self.storage_view, 1)
        row = QHBoxLayout()
        self.storage_scan_btn = QPushButton("Run storage scan (read-only)")
        self.storage_scan_btn.clicked.connect(self._run_scan)
        refresh = QPushButton("Reload last report"); refresh.clicked.connect(self._refresh_storage)
        row.addWidget(self.storage_scan_btn); row.addWidget(refresh); row.addStretch(1)
        v.addLayout(row)
        self._refresh_storage()
        return w

    def _refresh_storage(self) -> None:
        """Show the newest saved baseline. Display only: nothing is scanned or changed here."""
        loaded = storage_scan.load_latest_report(self.ctx.data_dir / "exports")
        if loaded is None:
            self.storage_view.setHtml("<span style='color:%s'>No storage report yet. Run a scan to create one."
                                      "</span>" % theme.MUTED)
            return
        reports, path = loaded
        parts = [f"<p style='color:{theme.MUTED}'>Report: {html.escape(path.name)}</p>"]
        for r in reports:
            state = " <b style='color:%s'>CANCELLED</b>" % theme.WARN if r.cancelled else ""
            parts.append(
                f"<h4 style='color:{theme.CYAN}'>{html.escape(r.root)}{state}</h4>"
                f"<p>{r.total_gb} GB in {r.files:,} files · cache-like {r.cache_like_gb} GB · "
                f"denied folders {r.denied_dirs} · links skipped {r.skipped_links} · read errors {r.errors}</p>")
            if r.top_children_gb:
                items = "".join(f"<li>{html.escape(k)}: {v} GB</li>" for k, v in list(r.top_children_gb.items())[:8])
                parts.append(f"<b>Largest folders</b><ul>{items}</ul>")
            if r.largest_files:
                items = "".join(f"<li>{f.size_mb} MB · {html.escape(f.path)}</li>" for f in r.largest_files[:10])
                parts.append(f"<b>Largest files</b><ul>{items}</ul>")
        self.storage_view.setHtml("".join(parts))

    def _build_permissions(self) -> QWidget:
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 6, 0, 0)
        info = QLabel("Actions that need your approval appear here. Nothing runs until you approve.\n"
                      "Timeouts and Emergency Stop count as Deny.")
        info.setObjectName("muted"); info.setWordWrap(True); v.addWidget(info)
        self.confirm_list = QListWidget(); v.addWidget(self.confirm_list, 1)
        self.perm_empty = QLabel("No pending approvals."); self.perm_empty.setObjectName("muted"); v.addWidget(self.perm_empty)
        return w

    def _build_memory(self) -> QWidget:
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 6, 0, 0)
        t = QLabel("Memory engine: not active (arrives in Phase 5).\n\n"
                   "Stored memories: 0\nLocation: D:\\Sentinex\\data (local only, never uploaded)\n"
                   "You will be able to inspect, correct, delete and export everything.")
        t.setObjectName("muted"); t.setWordWrap(True); v.addWidget(t); v.addStretch(1)
        return w

    def _build_diagnostics(self) -> QWidget:
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 6, 0, 0)
        self.diag = QTextBrowser(); v.addWidget(self.diag, 1)
        row = QHBoxLayout()
        self.scan_btn = QPushButton("Run storage scan (read-only)"); self.scan_btn.clicked.connect(self._run_scan)
        test_btn = QPushButton("Test approval prompt"); test_btn.clicked.connect(self._test_confirmation)
        refresh = QPushButton("Refresh"); refresh.clicked.connect(self._refresh_diag)
        for b in (self.scan_btn, test_btn, refresh):
            row.addWidget(b)
        v.addLayout(row)
        self._refresh_diag()
        return w

    def _refresh_diag(self) -> None:
        g = self.ctx.guard.blocked
        ok, n = self.ctx.audit.verify()
        lines = [
            f"<b>Python</b> {platform.python_version()} — {sys.executable}",
            f"<b>Workspace</b> {self.ctx.base}",
            f"<b>Partition guard</b> query {'OK' if g.query_ok else 'FAILED (letter allowlist only)'}; "
            f"blocked volumes detected: {len(g.volume_ids)}; blocked letters: {', '.join(sorted(g.letters)) or 'none'}",
            f"<b>Allowed drives</b> C:, D: (EFI, MSR, Recovery always denied)",
            f"<b>Audit log</b> {'intact' if ok else 'TAMPERED'} — {n} entries",
            f"<b>Emergency stop</b> {'ACTIVE' if self.ctx.control.stopped else 'clear'} · "
            f"<b>Paused</b> {'yes' if self.ctx.control.paused else 'no'}",
        ]
        self.diag.setHtml("<br>".join(lines))

    # ---------- monitoring
    _last_snapshot: Snapshot | None = None

    def _submit(self, fn) -> None:
        """Run fn on the worker pool. Silently does nothing once the window is closing,
        so late timers or queued callbacks never touch a shut-down pool."""
        if self._closing:
            return
        try:
            self.ctx.pool.submit(fn)
        except RuntimeError:  # pool already shut down (window closing)
            pass

    def _request_snapshot(self) -> None:
        if self._closing or self._snapshot_busy:
            return
        self._snapshot_busy = True

        def work():
            try:
                s = snapshot()
                self.ctx.bus.publish(Event(topic=Topics.MONITOR_SNAPSHOT, payload=s, source_module="monitoring"))
            finally:
                self._snapshot_busy = False
        self._submit(work)

    def _show_snapshot(self, s: Snapshot) -> None:
        self._last_snapshot = s
        self._bar("CPU", s.cpu_percent, f"{s.cpu_percent:.0f}%")
        self._bar("RAM", s.ram_percent, f"{s.ram_used_gb} / {s.ram_total_gb} GB")
        for d in s.disks:
            self._bar(d.drive, d.percent, f"{d.free_gb} GB free of {d.total_gb}")
        self.ollama_lbl.setText(f"Ollama: {'running' if s.ollama_up else 'not reachable'}   ·   "
                                f"Sentinex RAM: {s.process_rss_mb} MB")

    def _bar(self, key: str, pct: float, text: str) -> None:
        if key in self.bars:
            bar, lbl = self.bars[key]
            bar.setValue(int(pct)); lbl.setText(text)

    # ---------- storage scan
    def _run_scan(self) -> None:
        self.scan_btn.setEnabled(False); self.storage_scan_btn.setEnabled(False)
        self._say("Sentinex", "Starting a read-only storage scan of D: and your user folder. Nothing will be changed.")
        roots = ["D:\\", self.ctx.guard.policy.user_home]

        def work():
            try:
                reps = [storage_scan.scan_root(r, self.ctx.guard, self.ctx.control) for r in roots]
                path = storage_scan.save_report(reps, self.ctx.data_dir / "exports")
                self.ctx.audit.record("storage_scan", outcome="ok", detail={"report": str(path)})
                self.scan_done.emit((reps, path, None))
            except Exception as exc:
                self.scan_done.emit((None, None, str(exc)))
        self._submit(work)

    def _on_scan_done(self, res) -> None:
        reps, path, err = res
        self.scan_btn.setEnabled(True); self.storage_scan_btn.setEnabled(True)
        if err:
            self._say("Sentinex", f"Storage scan failed: {err}")
            return
        lines = []
        for r in reps:
            top = ", ".join(f"{k} {v} GB" for k, v in list(r.top_children_gb.items())[:4])
            lines.append(f"{r.root}: {r.total_gb} GB in {r.files:,} files ({r.seconds}s"
                         f"{', CANCELLED' if r.cancelled else ''}). Largest: {top}. Cache-like: {r.cache_like_gb} GB.")
        self._say("Sentinex", "Storage scan complete (read-only).\n" + "\n".join(lines) + f"\nReport saved: {path}")
        self._refresh_storage()

    # ---------- confirmations
    def _test_confirmation(self) -> None:
        action = ActionRequest(tool="demo.noop", args={"note": "approval prompt test"}, origin=Origin.LOCAL_UI,
                               reason="Diagnostics test of the approval panel")
        dec = Decision(outcome=Outcome.CONFIRM, tier=Tier.CONFIRM, rule_id="demo", explanation="Test only; does nothing.")

        def work():
            ok = self.ctx.confirmations.request(action, dec, "TEST: harmless no-op action (does nothing)", timeout=60)
            self.ctx.bus.publish(Event(topic="activity", payload=f"Test approval result: {'APPROVED' if ok else 'DENIED'}"))
        self._submit(work)
        self.tabs.setCurrentIndex(1)

    def _add_pending(self, p) -> None:
        item = QListWidgetItem(); w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(4, 4, 4, 4)
        lbl = QLabel(f"<b>Tier {int(p.decision.tier)}</b> · {p.action.tool}<br>{p.summary}<br>"
                     f"<span style='color:{theme.MUTED}'>{p.decision.explanation}</span>")
        lbl.setWordWrap(True)
        a = QPushButton("Approve"); a.setObjectName("approve"); d = QPushButton("Deny"); d.setObjectName("deny")
        a.clicked.connect(lambda: self.ctx.confirmations.answer(p.id, True))
        d.clicked.connect(lambda: self.ctx.confirmations.answer(p.id, False))
        h.addWidget(lbl, 1); h.addWidget(a); h.addWidget(d)
        item.setSizeHint(w.sizeHint())
        self.confirm_list.addItem(item); self.confirm_list.setItemWidget(item, w)
        self._confirm_widgets[p.id] = item
        self.perm_empty.hide()
        self._update_perm_tab()
        self.tabs.setCurrentWidget(self.perm_tab)  # make the request impossible to miss
        self._say("Sentinex", f"I need your approval: {p.action.tool}. Open the Permissions tab and click "
                  "Approve or Deny (no answer counts as Deny).")

    def _remove_pending(self, p) -> None:
        item = self._confirm_widgets.pop(p.id, None)
        if item is not None:
            self.confirm_list.takeItem(self.confirm_list.row(item))
        self.perm_empty.setVisible(not self._confirm_widgets)
        self._update_perm_tab()

    def _update_perm_tab(self) -> None:
        n = len(self._confirm_widgets)
        self.tabs.setTabText(self.tabs.indexOf(self.perm_tab), f"Permissions ({n})" if n else "Permissions")

    # ---------- controls
    def _estop(self) -> None:
        self.ctx.control.emergency_stop()

    def _pause(self) -> None:
        self.ctx.control.pause()

    def _start(self) -> None:
        if self.ctx.control.stopped:
            if QMessageBox.question(self, "Reset emergency stop",
                                    "Reset the emergency stop and resume normal operation?") != QMessageBox.Yes:
                return
            self.ctx.control.reset()
        self.ctx.control.resume()

    def _open_settings(self, first_run: bool = False) -> None:
        dlg = SettingsDialog(self.ctx.settings, first_run=first_run, parent=self)
        dlg.setStyleSheet(theme.QSS)
        if dlg.exec():
            self.ctx.settings = dlg.result_settings()
            changes = self.ctx.settings_store.save(self.ctx.settings, source="settings_dialog")
            self.ctx.audit.record("settings_saved", detail={"language": self.ctx.settings.language,
                                                            "voice": self.ctx.settings.voice, "changes": changes})
            self._log("Settings saved.")

    def maybe_first_run(self) -> None:
        if not self.ctx.settings.first_run_done:
            self._open_settings(first_run=True)

    # ---------- events
    def _log(self, text: str) -> None:
        self.activity.insertItem(0, f"{datetime.now():%H:%M:%S}  {text}")
        while self.activity.count() > 300:
            self.activity.takeItem(self.activity.count() - 1)

    def _on_event(self, ev: Event) -> None:
        t = ev.topic
        if t == Topics.MONITOR_SNAPSHOT:
            self._show_snapshot(ev.payload); return
        if t == Topics.SYSTEM_ESTOP:
            self.banner.show(); self.state_pill.setText("●  STOPPED"); self._set_pill(self.state_pill, theme.DANGER)
            self.viz.set_state("off"); self._log("EMERGENCY STOP")
        elif t == Topics.SYSTEM_PAUSE:
            self.state_pill.setText("●  PAUSED"); self._set_pill(self.state_pill, theme.WARN); self._log("Paused")
        elif t == Topics.SYSTEM_RESUME:
            if not self.ctx.control.stopped:
                self.banner.hide(); self.state_pill.setText("●  READY"); self._set_pill(self.state_pill, theme.OK)
            self._log("Resumed")
        elif t == TOPIC_PENDING:
            self._add_pending(ev.payload); self._log(f"Approval requested: {ev.payload.action.tool}")
        elif t == TOPIC_RESOLVED:
            self._remove_pending(ev.payload)
            self._log(f"Approval {'granted' if ev.payload.approved else 'denied'}: {ev.payload.action.tool}")
        elif t == "activity":
            self._log(str(ev.payload))
        elif t == Topics.REPLY_READY:
            self._on_reply(ev.payload)
        elif t == "voice.state":
            self._on_voice_state(ev.payload["state"])
        elif t == Topics.REQUEST_RECEIVED and getattr(ev.payload, "origin", None) == Origin.VOICE:
            self._on_voice_request(ev.payload)
        self._refresh_diag()

    # ---------- voice
    def _toggle_listening(self) -> None:
        if self.voice.state.value == "OFF":
            if not self.voice.start_listening():
                self._log("Voice refused: emergency stop is active")
        else:
            self.voice.stop_listening()

    def _talk(self) -> None:
        self.voice.begin_capture()

    def _on_voice_state(self, state: str) -> None:
        on = state != "OFF"
        self.mic_pill.setText("●  MIC OPEN" if state == "LISTENING" else "●  MIC OFF")
        self._set_pill(self.mic_pill, theme.OK if state == "LISTENING" else theme.MUTED)
        self.voice_pill.setText(f"🔊  VOICE {state}" if on else "🔇  VOICE MUTED")
        self._set_pill(self.voice_pill, theme.OK if on else theme.MUTED)
        self.listen_btn.setText("Disable Listening" if on else "Enable Listening")
        self.talk_btn.setEnabled(state in ("IDLE", "SPEAKING"))
        self.viz.set_state(state.lower())

    def _on_voice_request(self, req) -> None:
        self._say(self.ctx.settings.user_name, req.text)
        self.ctx.audit.record("user_message", origin=Origin.VOICE.value, detail={"chars": len(req.text)})
        if self.voice and not self.brain:
            self._say("Sentinex", "No language model is connected, so I can't answer yet.")
            self.voice.finish_turn()

    def _on_reply(self, r: dict) -> None:
        self._say("Sentinex", r["text"])
        if r["origin"] == Origin.VOICE.value and self.voice:
            spoken = r.get("speech") or r["text"]
            self._log("Speaking: " + spoken[:120].replace("\n", " "))  # visible proof of exactly what goes to the speaker
            self._submit(lambda: self.voice.speak(spoken, r["language"]))
        elif self.voice:
            self.voice.finish_turn()

    def closeEvent(self, e) -> None:
        self._closing = True
        if self.voice:
            self.voice.shutdown("close")
        self.timer.stop()
        self.ctx.audit.record("app_stop")
        self.bridge.close()
        self.ctx.pool.shutdown(wait=False, cancel_futures=True)
        super().closeEvent(e)
