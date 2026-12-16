"""Real audio devices via sounddevice. Hardware only: verified by hand, not by pytest."""

from __future__ import annotations

import queue
from typing import Iterator

import numpy as np

from voice.audio_io import FRAME_SAMPLES, SAMPLE_RATE, AudioSink, AudioSource


class MicSource(AudioSource):
    """Opens the microphone only when frames() starts; close() releases it."""

    def __init__(self) -> None:
        self._q: queue.Queue[np.ndarray | None] = queue.Queue(maxsize=200)
        self._stream = None
        self._closed = False

    def frames(self) -> Iterator[np.ndarray]:
        import sounddevice as sd

        def cb(indata, n, t, status):
            if not self._closed:
                try:
                    self._q.put_nowait(indata[:, 0].copy())
                except queue.Full:
                    pass

        self._stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16",
                                      blocksize=FRAME_SAMPLES, callback=cb)
        self._stream.start()
        while not self._closed:
            try:
                f = self._q.get(timeout=0.2)
            except queue.Empty:
                continue
            if f is not None:
                yield f

    def close(self) -> None:
        self._closed = True
        s, self._stream = self._stream, None
        if s is not None:
            s.stop(); s.close()


class SpeakerSink(AudioSink):
    def play(self, samples: np.ndarray, rate: int) -> None:
        import sounddevice as sd
        sd.play(samples, rate, blocking=True)

    def stop(self) -> None:
        import sounddevice as sd
        sd.stop()
