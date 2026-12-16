"""Speech-to-text behind a Transcriber interface; faster-whisper loads lazily."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np


class Transcriber(ABC):
    @abstractmethod
    def transcribe(self, samples: np.ndarray, lang: str | None = None) -> str:
        """16 kHz mono int16 in, text out. lang None = auto-detect."""


class FakeTranscriber(Transcriber):
    def __init__(self, text: str = "") -> None:
        self.text, self.calls = text, []

    def transcribe(self, samples, lang=None):
        self.calls.append((len(samples), lang))
        return self.text


class FasterWhisperTranscriber(Transcriber):
    """CPU int8. Reads only from a local directory (no network, no downloads)."""

    def __init__(self, model_dir: str | Path, threads: int = 4) -> None:
        self._dir, self._threads, self._model = Path(model_dir), threads, None

    def _load(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            self._model = WhisperModel(str(self._dir), device="cpu", compute_type="int8",
                                       cpu_threads=self._threads, local_files_only=True)
        return self._model

    def transcribe(self, samples, lang=None):
        audio = samples.astype(np.float32) / 32768.0
        segs, _ = self._load().transcribe(audio, language=lang, beam_size=1, vad_filter=False)
        return " ".join(s.text.strip() for s in segs).strip()
