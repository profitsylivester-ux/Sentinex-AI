"""User settings (D:\\Sentinex\\data\\settings.json). Typed, validated, safe defaults."""

from __future__ import annotations

import logging

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class Settings(BaseModel):
    user_name: str = "Faida"
    language: Literal["en", "sw"] = "en"
    voice: Literal["female", "male"] = "female"
    # Piper English voice file name (without .onnx) in models\\tts. If the file is missing, lessac is used.
    english_voice: str = Field(default="en_US-lessac-medium", pattern=r"^en_(?:US|GB)-[a-z0-9_]+-(?:x_low|low|medium|high)$")
    stt_model_en: str = Field(default="faster-whisper-small.en", pattern=r"^faster-whisper-[a-z0-9.\-]{1,40}$")  # folder in models/stt used when language is "en"; falls back to faster-whisper-small
    voice_debug: bool = False              # opt-in: keep ONLY the last capture in data/debug and log its transcript
    # Part of the input device name. "" = automatic (system default, unless that is a virtual cable/loopback, then the
    # first real microphone); "default" = exactly the system default. An unknown name falls back to automatic.
    microphone: str = Field(default="", max_length=120, pattern=r"^[^\x00-\x1f]*$")
    auto_enable_mic: bool = False          # opt-in, OFF by default (locked)
    speak_greeting: bool = True            # spoken output stays muted until listening is first enabled
    transcript_retention: bool = False     # OFF by default (locked)
    quiet_hours_start: str = Field(default="22:00", pattern=r"^\d{2}:\d{2}$")
    quiet_hours_end: str = Field(default="07:00", pattern=r"^\d{2}:\d{2}$")
    chat_model: str = "llama3.2:3b"        # local Ollama model name (D-021, proposed)
    first_run_done: bool = False


log = logging.getLogger("sentinex.settings")
USER_SAVE = "settings_dialog"   # the only code path allowed to change `language`


def _diff(old: dict, new: dict) -> list[dict]:
    return [{"key": k, "from": old.get(k), "to": new.get(k)} for k in sorted(set(old) | set(new)) if old.get(k) != new.get(k)]


class SettingsStore:
    """Reads data/settings.json and is the ONLY writer. Every write is logged (key, old, new, source).
    `language` can change only when the source is the Settings dialog Save button."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._seen = self.path.with_name("settings.lastseen.json")  # copy of what this program last read/wrote (for outside-edit detection)
        self.external_changes: list[dict] = []

    def load(self) -> Settings:
        if self.path.exists():
            try:
                s = Settings.model_validate_json(self.path.read_text(encoding="utf-8"))
                self._check_outside_edit(s)
                return s
            except Exception:
                bad = self.path.with_suffix(".invalid.json")
                self.path.replace(bad)  # keep the bad file for inspection, start from defaults
                log.warning("settings.json was invalid; kept as %s", bad.name)
        return Settings()

    def _check_outside_edit(self, now: Settings) -> None:
        """If the file differs from what Sentinex last saw, something else changed it (Notepad, restore script, ...)."""
        try:
            before = json.loads(self._seen.read_text(encoding="utf-8")) if self._seen.exists() else None
        except (OSError, ValueError):
            before = None
        cur = now.model_dump()
        if before is not None and before != cur:
            self.external_changes = _diff(before, cur)
            log.warning("settings.json changed OUTSIDE Sentinex since last run: %s", self.external_changes)
        self._remember(cur)

    def _remember(self, data: dict) -> None:
        try:
            self._seen.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError:
            pass

    def save(self, s: Settings, source: str = "unknown") -> list[dict]:
        """Write settings; returns the list of changes. Refuses to change `language` unless source == USER_SAVE."""
        try:
            old = Settings.model_validate_json(self.path.read_text(encoding="utf-8")).model_dump() if self.path.exists() else Settings().model_dump()
        except Exception:
            old = Settings().model_dump()
        new = s.model_dump()
        if new.get("language") != old.get("language") and source != USER_SAVE:
            log.warning("blocked language change %r -> %r from %r (only the Settings dialog may change it)",
                        old.get("language"), new.get("language"), source)
            new["language"] = old["language"]
            s = Settings.model_validate(new)
        changes = _diff(old, new)
        if not changes and self.path.exists():
            return []                                   # nothing to write; never touch the file for no reason
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(new, indent=2), encoding="utf-8")
        tmp.replace(self.path)  # atomic
        self._remember(new)
        log.info("settings written by %s: %s", source, changes)
        return changes
