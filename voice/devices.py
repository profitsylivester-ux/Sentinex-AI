"""Real audio devices via sounddevice. Hardware only: verified by hand, not by pytest."""

from __future__ import annotations

import queue
from typing import Iterator

import numpy as np

from voice.audio_io import FRAME_SAMPLES, SAMPLE_RATE, AudioSink, AudioSource


class MicSource(AudioSource):
    """Opens the microphone only when frames() starts; close() releases it."""

    def __init__(self, device: int | None = None) -> None:
        self._device = device   # None = system default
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

        self._stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16", device=self._device,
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
    """Plays through an OutputStream and only returns after the device has really drained, then waits one
    device latency. (sd.play on Windows can return while the last buffer is still queued, which cut the last
    syllable.) The speaker also appends 250 ms of silence."""

    def __init__(self) -> None:
        self._stream = None
        self._aborted = False

    def play(self, samples: np.ndarray, rate: int) -> None:
        import time

        import sounddevice as sd
        data = np.ascontiguousarray(samples, dtype=np.int16).reshape(-1, 1)
        stream = sd.OutputStream(samplerate=rate, channels=1, dtype="int16")
        self._stream = stream
        self._aborted = False
        try:
            stream.start()
            stream.write(data)          # blocks until all frames are handed to the device
            time.sleep(max(0.0, float(stream.latency)) + 0.05)  # let the device buffer empty before closing
        except Exception:
            if not self._aborted:       # an abort from stop() (barge-in, e-stop) is expected, not an error
                raise
        finally:
            self._stream = None
            try:
                stream.stop(); stream.close()
            except Exception:
                pass

    def stop(self) -> None:
        s = self._stream
        if s is not None:
            self._aborted = True
            try:
                s.abort()               # barge-in / e-stop: stop immediately
            except Exception:
                pass
