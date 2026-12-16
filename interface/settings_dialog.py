"""Settings dialog; doubles as the first-run welcome wizard."""

from __future__ import annotations

from PySide6.QtCore import QTime, Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                               QLabel, QLineEdit, QTimeEdit, QVBoxLayout)

from core.settings import Settings


class _NoWheelCombo(QComboBox):
    """A scroll of the mouse wheel over the dialog must never change a choice (it silently flipped English to Kiswahili)."""
    def __init__(self) -> None:
        super().__init__()
        self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, e) -> None:
        e.ignore()


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, first_run: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Welcome to Sentinex" if first_run else "Sentinex Settings")
        self.setMinimumWidth(440)
        lay = QVBoxLayout(self)
        if first_run:
            intro = QLabel("Choose your language and Sentinex's voice. You can change these later in Settings.\n"
                           "The microphone stays OFF until you click Enable Listening.")
            intro.setWordWrap(True); intro.setObjectName("muted")
            lay.addWidget(intro)

        form = QFormLayout()
        self.name = QLineEdit(settings.user_name)
        self.lang = _NoWheelCombo(); self.lang.addItem("English", "en"); self.lang.addItem("Kiswahili", "sw")
        self.lang.setCurrentIndex(0 if settings.language == "en" else 1)
        self.voice = _NoWheelCombo(); self.voice.addItem("Female voice", "female"); self.voice.addItem("Male voice", "male")
        self.voice.setCurrentIndex(0 if settings.voice == "female" else 1)
        self.auto_mic = QCheckBox("Auto-enable microphone on startup (off by default)")
        self.auto_mic.setChecked(settings.auto_enable_mic)
        self.greet = QCheckBox("Speak the startup greeting (after listening is first enabled)")
        self.greet.setChecked(settings.speak_greeting)
        self.transcripts = QCheckBox("Keep voice transcripts (off by default)")
        self.transcripts.setChecked(settings.transcript_retention)
        self.q_start = QTimeEdit(QTime.fromString(settings.quiet_hours_start, "HH:mm")); self.q_start.setDisplayFormat("HH:mm")
        self.q_end = QTimeEdit(QTime.fromString(settings.quiet_hours_end, "HH:mm")); self.q_end.setDisplayFormat("HH:mm")

        form.addRow("Your name", self.name)
        form.addRow("Language", self.lang)
        form.addRow("Voice", self.voice)
        form.addRow("Quiet hours from", self.q_start)
        form.addRow("Quiet hours to", self.q_end)
        lay.addLayout(form)
        for w in (self.auto_mic, self.greet, self.transcripts):
            lay.addWidget(w)
        note = QLabel("Voice output and microphone features arrive in Phase 2.")
        note.setObjectName("muted"); lay.addWidget(note)

        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._base = settings

    def result_settings(self) -> Settings:
        return self._base.model_copy(update={
            "user_name": self.name.text().strip()[:40] or "Faida",
            "language": self.lang.currentData(),
            "voice": self.voice.currentData(),
            "auto_enable_mic": self.auto_mic.isChecked(),
            "speak_greeting": self.greet.isChecked(),
            "transcript_retention": self.transcripts.isChecked(),
            "quiet_hours_start": self.q_start.time().toString("HH:mm"),
            "quiet_hours_end": self.q_end.time().toString("HH:mm"),
            "first_run_done": True,
        })
