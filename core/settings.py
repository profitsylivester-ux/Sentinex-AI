"""User settings (D:\\Sentinex\\data\\settings.json). Typed, validated, safe defaults."""

from __future__ import annotations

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


class SettingsStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> Settings:
        if self.path.exists():
            try:
                return Settings.model_validate_json(self.path.read_text(encoding="utf-8"))
            except Exception:
                bad = self.path.with_suffix(".invalid.json")
                self.path.replace(bad)  # keep the bad file for inspection, start from defaults
        return Settings()

    def save(self, s: Settings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(s.model_dump(), indent=2), encoding="utf-8")
        tmp.replace(self.path)  # atomic
