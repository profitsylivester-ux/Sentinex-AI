"""Voice-activity detection: Silero VAD (ONNX) plus an endpointer.

`Endpointer` is pure logic over a per-frame speech probability, so it is
testable without the model. `SileroVad` needs models/vad/silero_vad.onnx.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np

from voice.audio_io import FRAME_MS, FRAME_SAMPLES, SAMPLE_RATE

_CTX = 64  # Silero v5 prepends the last 64 samples of the previous chunk


class SileroVad:
    def __init__(self, model_path: str | Path) -> None:
        import onnxruntime as ort
        opts = ort.SessionOptions()
        opts.inter_op_num_threads = opts.intra_op_num_threads = 1
        self._s = ort.InferenceSession(str(model_path), opts, providers=["CPUExecutionProvider"])
        self.reset()

    def reset(self) -> None:
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._ctx = np.zeros(_CTX, dtype=np.float32)

    def prob(self, frame: np.ndarray) -> float:
        if len(frame) != FRAME_SAMPLES:
            raise ValueError(f"frame must be {FRAME_SAMPLES} samples")
        x = frame.astype(np.float32) / 32768.0
        inp = np.concatenate([self._ctx, x])[None, :]
        out, self._state = self._s.run(None, {"input": inp, "state": self._state,
                                               "sr": np.array(SAMPLE_RATE, dtype=np.int64)})
        self._ctx = x[-_CTX:]
        return float(out[0][0])


class Endpointer:
    """Collects one utterance: starts after `start_ms` of speech, ends after
    `end_ms` of silence, gives up past `max_ms`. Keeps `pre_ms` of lead-in."""

    def __init__(self, prob: Callable[[np.ndarray], float], threshold: float = 0.5,
                 start_ms: int = 96, end_ms: int = 700, pre_ms: int = 320, max_ms: int = 30_000) -> None:
        self._prob, self._thr = prob, threshold
        self._start_n = max(1, start_ms // FRAME_MS)
        self._end_n = max(1, end_ms // FRAME_MS)
        self._pre_n = pre_ms // FRAME_MS
        self._max_n = max_ms // FRAME_MS
        self.reset()

    def reset(self) -> None:
        self._pre: list[np.ndarray] = []
        self._buf: list[np.ndarray] = []
        self._speech_run = self._silence_run = self._total = 0
        self._active = False

    def feed(self, frame: np.ndarray) -> np.ndarray | None:
        """Returns the finished utterance (int16) or None while still collecting."""
        speech = self._prob(frame) >= self._thr
        if not self._active:
            self._pre.append(frame)
            self._pre = self._pre[-(self._pre_n + self._start_n):]
            self._speech_run = self._speech_run + 1 if speech else 0
            if self._speech_run >= self._start_n:
                self._active = True
                self._buf = list(self._pre)
                self._total = len(self._buf)
                self._silence_run = 0
            return None
        self._buf.append(frame)
        self._total += 1
        self._silence_run = 0 if speech else self._silence_run + 1
        if self._silence_run >= self._end_n or self._total >= self._max_n:
            out = np.concatenate(self._buf)
            self.reset()
            return out
        return None
