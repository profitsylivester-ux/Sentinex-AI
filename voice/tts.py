"""Text-to-speech behind a Speaker interface; Piper backend.

`GatedSpeaker` enforces the rules: silent until listening was first enabled
(settings), and silenced instantly by `mute()` (e-stop). Language routing:
the Swahili voice is used only for text that is Swahili; everything else is English.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np

from voice.audio_io import AudioSink
from voice.lang import looks_swahili


class Speaker(ABC):
    @abstractmethod
    def speak(self, text: str, lang: str = "en") -> bool:
        """True if audio was produced and played."""

    @abstractmethod
    def stop(self) -> None: ...


class FakeSpeaker(Speaker):
    def __init__(self) -> None:
        self.said: list[tuple[str, str]] = []
        self.stops = 0

    def speak(self, text, lang="en"):
        self.said.append((text, lang))
        return True

    def stop(self):
        self.stops += 1


class GatedSpeaker(Speaker):
    def __init__(self, inner: Speaker, enabled: bool = False) -> None:
        self._inner, self.enabled = inner, enabled

    def enable(self) -> None:
        self.enabled = True

    def mute(self) -> None:
        self.enabled = False
        self._inner.stop()

    def speak(self, text, lang="en"):
        return self._inner.speak(text, lang) if self.enabled and text.strip() else False

    def stop(self):
        self._inner.stop()


TAIL_SILENCE_MS = 250  # the sound card cuts the last buffer when playback ends; silence takes the cut


class PiperSpeaker(Speaker):
    def __init__(self, voices: dict[str, str | Path], sink: AudioSink) -> None:
        if "en" not in voices:
            raise ValueError("an 'en' voice is required")
        self._paths = {k: Path(v) for k, v in voices.items()}
        self._loaded: dict[str, object] = {}
        self._sink = sink

    def key_for(self, text: str, lang: str = "en") -> str:
        """Which voice speaks this text. The Swahili voice is used only when the TEXT is Swahili:
        the interface language setting alone must never make English sentences use it."""
        return "sw" if "sw" in self._paths and looks_swahili(text) else "en"

    def voice_file(self, key: str) -> Path:
        return self._paths[key]

    def _voice(self, key: str):
        if key not in self._loaded:
            from piper import PiperVoice
            self._loaded[key] = PiperVoice.load(str(self._paths[key]))
        return self._loaded[key]

    def speak(self, text, lang="en"):
        chunks = list(self._voice(self.key_for(text, lang)).synthesize(text))
        if not chunks:
            return False
        audio = np.concatenate([c.audio_int16_array for c in chunks])
        rate = chunks[0].sample_rate  # rate comes from the voice itself, never a constant
        audio = np.concatenate([audio, np.zeros(rate * TAIL_SILENCE_MS // 1000, dtype=audio.dtype)])
        self._sink.play(audio, rate)
        return True

    def stop(self):
        self._sink.stop()
