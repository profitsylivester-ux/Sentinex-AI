import numpy as np
import pytest

from voice.audio_io import (FRAME_SAMPLES, ArraySource, FakeSink, WavSource, write_wav)


def test_frames_are_fixed_size_and_tail_padded():
    src = ArraySource(np.ones(FRAME_SAMPLES * 2 + 10, dtype=np.int16))
    fr = list(src.frames())
    assert len(fr) == 3 and all(len(f) == FRAME_SAMPLES for f in fr)
    assert fr[2][10:].sum() == 0 and fr[2][:10].sum() == 10


def test_close_stops_iteration():
    src = ArraySource(np.ones(FRAME_SAMPLES * 5, dtype=np.int16))
    it = src.frames()
    next(it)
    src.close()
    assert list(it) == []


def test_wav_round_trip(tmp_path):
    data = (np.arange(1000) % 200).astype(np.int16)
    write_wav(tmp_path / "a.wav", data)
    got = np.concatenate(list(WavSource(tmp_path / "a.wav").frames()))[:1000]
    assert (got == data).all()


def test_wav_wrong_rate_rejected(tmp_path):
    write_wav(tmp_path / "b.wav", np.zeros(100, dtype=np.int16), rate=44100)
    with pytest.raises(ValueError):
        WavSource(tmp_path / "b.wav")


def test_fake_sink_records():
    s = FakeSink()
    s.play(np.zeros(4, dtype=np.int16), 22050)
    s.stop()
    assert len(s.played) == 1 and s.stops == 1
