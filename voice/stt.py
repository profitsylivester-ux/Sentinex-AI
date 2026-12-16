"""Speech-to-text behind a Transcriber interface; faster-whisper loads lazily."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np


# Vocabulary hint for the recogniser (Whisper "initial_prompt"). It only biases spelling of words that were
# really spoken; it cannot make Sentinex do anything, because commands still go through the normal parser.
COMMAND_WORDS = ["my tasks", "my reminders", "agenda", "status", "remind me", "remember that", "open notepad"]
# Measured on 21 generated utterances (3 voices x 7 commands): no hint 19 correct, "Commands: a, b, c" list 20,
# this sentence-style prompt 21. A list-style prompt once turned "my tasks" into "my tests".
COMMAND_HINT = ("My tasks. My reminders. Agenda. Status. Remind me to call Ann. "
                "Remember that my dog is called Biscuit. Open Notepad.")


def looks_like_prompt_echo(text: str) -> bool:
    """Whisper sometimes 'hears' its own prompt in noise or silence. Such a transcript is dropped."""
    t = re.sub(r"[^a-z ]", " ", text.lower())
    t = " ".join(t.split())
    if not t:
        return False
    hits = sum(w in t for w in COMMAND_WORDS) + (1 if "commands" in t else 0)
    return t == " ".join(re.sub(r"[^a-z ]", " ", COMMAND_HINT.lower()).split()) or hits >= 4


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

    def __init__(self, model_dir: str | Path, threads: int = 4, initial_prompt: str | None = COMMAND_HINT,
                 beam_size: int = 1) -> None:
        self._dir, self._threads, self._model = Path(model_dir), threads, None
        self._prompt, self._beam = initial_prompt, beam_size

    def _load(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            self._model = WhisperModel(str(self._dir), device="cpu", compute_type="int8",
                                       cpu_threads=self._threads, local_files_only=True)
        return self._model

    def transcribe(self, samples, lang=None):
        audio = samples.astype(np.float32) / 32768.0
        segs, _ = self._load().transcribe(audio, language=lang, beam_size=self._beam, vad_filter=False,
                                           initial_prompt=self._prompt, condition_on_previous_text=False,
                                           without_timestamps=True)  # no state is carried between utterances
        return " ".join(s.text.strip() for s in segs).strip()
