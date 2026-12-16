"""VAD, STT and TTS tests. Fake-based tests always run; real-model tests are
skipped (with the reason) if the model files are absent."""
from pathlib import Path

import numpy as np
import pytest

from voice.audio_io import FRAME_SAMPLES, FakeSink, chunk, resample
from voice.stt import FakeTranscriber, FasterWhisperTranscriber
from voice.tts import FakeSpeaker, GatedSpeaker, PiperSpeaker
from voice.vad import Endpointer, SileroVad

M = Path(__file__).resolve().parent.parent / "models"
VAD, EN, SW, STT = (M / "vad/silero_vad.onnx", M / "tts/en_US-lessac-medium.onnx",
                    M / "tts/sw_CD-lanfrica-medium.onnx", M / "stt/faster-whisper-small")
need = lambda p: pytest.mark.skipif(not p.exists(), reason=f"model missing: {p}")
LOUD = np.full(FRAME_SAMPLES, 1000, dtype=np.int16)
QUIET = np.zeros(FRAME_SAMPLES, dtype=np.int16)


def ep(**kw):  # fake detector: loud frames count as speech
    return Endpointer(lambda f: 1.0 if f.any() else 0.0, **kw)


def run(e, frames):
    return [o for o in (e.feed(f) for f in frames) if o is not None]


def test_endpointer_returns_utterance_after_silence():
    out = run(ep(), [QUIET] * 3 + [LOUD] * 10 + [QUIET] * 30)
    assert len(out) == 1 and out[0].any()
    assert len(out[0]) >= 10 * FRAME_SAMPLES


def test_endpointer_ignores_short_blip_and_silence():
    assert run(ep(), [QUIET] * 5 + [LOUD] + [QUIET] * 40) == []


def test_endpointer_max_length_cuts_off():
    out = run(ep(max_ms=640), [LOUD] * 100)
    assert out and len(out[0]) <= 21 * FRAME_SAMPLES


def test_endpointer_reusable():
    e = ep()
    assert len(run(e, [LOUD] * 5 + [QUIET] * 30)) == 1
    assert len(run(e, [LOUD] * 5 + [QUIET] * 30)) == 1


def test_gated_speaker_muted_until_enabled_and_mute_stops():
    inner = FakeSpeaker()
    g = GatedSpeaker(inner)
    assert g.speak("hi") is False and inner.said == []
    g.enable()
    assert g.speak("hi", "sw") is True and inner.said == [("hi", "sw")]
    assert g.speak("   ") is False
    g.mute()
    assert inner.stops == 1 and g.speak("again") is False


def test_fake_transcriber_records():
    t = FakeTranscriber("habari")
    assert t.transcribe(QUIET, "sw") == "habari" and t.calls == [(FRAME_SAMPLES, "sw")]


def test_piper_requires_en_voice():
    with pytest.raises(ValueError):
        PiperSpeaker({"sw": "x"}, FakeSink())


@pytest.fixture(scope="module")
def spoken():
    if not EN.exists():
        pytest.skip(f"model missing: {EN}")
    sink = FakeSink()
    sp = PiperSpeaker({"en": EN}, sink)
    assert sp.speak("Hello, this is a test of the Sentinex voice system.", "en")
    audio, rate = sink.played[0]
    return resample(audio, rate)


@need(EN)
def test_piper_english_produces_audio(spoken):
    assert len(spoken) > 16000 and np.abs(spoken).max() > 1000


@need(SW)
def test_piper_swahili_routes_to_swahili_voice():
    sink = FakeSink()
    sp = PiperSpeaker({"en": EN, "sw": SW}, sink)
    assert sp.speak("Habari ya asubuhi", "sw")
    assert sink.played[0][1] == 22050 and len(sink.played[0][0]) > 8000


@need(VAD)
@need(EN)
def test_silero_separates_speech_from_silence(spoken):
    v = SileroVad(VAD)
    sil = max(v.prob(f) for f in chunk(np.zeros(16000, dtype=np.int16)))
    v.reset()
    sp = max(v.prob(f) for f in chunk(spoken))
    assert sil < 0.2 and sp > 0.7


@need(VAD)
@need(EN)
def test_endpointer_with_real_vad_finds_the_sentence(spoken):
    v = SileroVad(VAD)
    pad = np.zeros(16000, dtype=np.int16)
    e = Endpointer(v.prob)
    out = run(e, chunk(np.concatenate([pad, spoken, pad])))
    assert len(out) == 1 and len(out[0]) > len(spoken) * 0.8


@need(STT)
@need(EN)
def test_whisper_transcribes_synthesised_english(spoken):
    t = FasterWhisperTranscriber(STT).transcribe(spoken, "en").lower()
    assert "sentinex" in t or "test" in t, t
