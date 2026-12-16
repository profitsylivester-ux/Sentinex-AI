"""Audio input/output behind small interfaces so tests never need a device.

Input is 16 kHz mono int16, delivered in fixed 32 ms frames (512 samples, the Silero VAD chunk size).
The real sounddevice backend is added last (Task 2.8) and is OFF until the
user enables listening.
"""

from __future__ import annotations

import wave
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator

import numpy as np

SAMPLE_RATE = 16_000
FRAME_MS = 32
FRAME_SAMPLES = SAMPLE_RATE * FRAME_MS // 1000


class AudioSource(ABC):
    @abstractmethod
    def frames(self) -> Iterator[np.ndarray]:
        """Yield int16 frames of FRAME_SAMPLES. Ends when the source closes."""

    @abstractmethod
    def close(self) -> None: ...


class AudioSink(ABC):
    @abstractmethod
    def play(self, samples: np.ndarray, rate: int) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...


def chunk(samples: np.ndarray) -> Iterator[np.ndarray]:
    """Split into whole frames; a short tail is zero-padded."""
    for i in range(0, len(samples), FRAME_SAMPLES):
        f = samples[i:i + FRAME_SAMPLES]
        if len(f) < FRAME_SAMPLES:
            f = np.pad(f, (0, FRAME_SAMPLES - len(f)))
        yield f.astype(np.int16)


class ArraySource(AudioSource):
    def __init__(self, samples: np.ndarray) -> None:
        self._samples, self._closed = samples, False

    def frames(self) -> Iterator[np.ndarray]:
        for f in chunk(self._samples):
            if self._closed:
                return
            yield f

    def close(self) -> None:
        self._closed = True


class WavSource(ArraySource):
    """Reads a 16 kHz mono 16-bit WAV. Anything else is rejected, not resampled."""

    def __init__(self, path: str | Path) -> None:
        with wave.open(str(path), "rb") as w:
            if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (SAMPLE_RATE, 1, 2):
                raise ValueError("WAV must be 16 kHz, mono, 16-bit")
            super().__init__(np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16))


class FakeSink(AudioSink):
    def __init__(self) -> None:
        self.played: list[tuple[np.ndarray, int]] = []
        self.stops = 0

    def play(self, samples: np.ndarray, rate: int) -> None:
        self.played.append((samples, rate))

    def stop(self) -> None:
        self.stops += 1


def write_wav(path: str | Path, samples: np.ndarray, rate: int = SAMPLE_RATE) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(samples.astype(np.int16).tobytes())


def resample(samples: np.ndarray, src: int, dst: int = SAMPLE_RATE) -> np.ndarray:
    """Linear resample to int16; adequate for speech tests and TTS playback."""
    if src == dst:
        return samples.astype(np.int16)
    n = int(len(samples) * dst / src)
    x = np.linspace(0, len(samples) - 1, n)
    return np.interp(x, np.arange(len(samples)), samples).astype(np.int16)
