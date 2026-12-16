import json
from pathlib import Path

import numpy as np
import pytest

from core.settings import Settings
from voice.factory import DEFAULT_EN, english_voice_path
from voice.lang import looks_swahili
from voice.tts import PiperSpeaker

TTS = Path(__file__).resolve().parent.parent / "models" / "tts"

ENGLISH = ["Hi Faida! It's good to hear from you. How can I help?", "You're welcome.", "Wi-Fi is a way for devices to connect to the internet without cables.",
           "I'm doing well, thanks. How about you?", "Sure, here is a short joke for you.", "Good morning!", "OK", "Habari is a Swahili greeting that means hello.",
           "I can chat and answer questions, and through commands I can save notes and set reminders."]
SWAHILI = ["Habari yako? Mimi ni mzima sana, asante.", "Karibu sana, ninaweza kukusaidia leo.", "Asante sana rafiki yangu, sijui lakini nitajaribu."]


@pytest.mark.parametrize("t", ENGLISH)
@pytest.mark.parametrize("lang", ["en", "sw"])
def test_english_text_never_uses_swahili_voice(t, lang):
    sp = PiperSpeaker({"en": "en.onnx", "sw": "sw.onnx"}, sink=None)
    assert sp.key_for(t, lang) == "en"          # even when the interface language setting is "sw"


@pytest.mark.parametrize("t", SWAHILI)
def test_swahili_text_uses_swahili_voice(t):
    sp = PiperSpeaker({"en": "en.onnx", "sw": "sw.onnx"}, sink=None)
    assert looks_swahili(t) and sp.key_for(t, "en") == "sw"


def test_without_swahili_voice_everything_is_english():
    assert PiperSpeaker({"en": "en.onnx"}, sink=None).key_for(SWAHILI[0], "sw") == "en"


class _Chunk:
    def __init__(self, rate): self.sample_rate, self.audio_int16_array = rate, np.zeros(100, dtype=np.int16)


class _Voice:
    def __init__(self, rate, tag, log): self.rate, self.tag, self.log = rate, tag, log
    def synthesize(self, text):
        self.log.append(self.tag); return [_Chunk(self.rate)]


class _Sink:
    def __init__(self): self.played = []
    def play(self, audio, rate): self.played.append(rate)
    def stop(self): pass


def test_sample_rate_comes_from_the_voice_not_a_constant(monkeypatch):
    import piper
    log = []
    rates = {"en.onnx": 16000, "sw.onnx": 24000, "en2.onnx": 22050}
    monkeypatch.setattr(piper.PiperVoice, "load", staticmethod(lambda p: _Voice(rates[Path(p).name], Path(p).name, log)))
    for en in ("en.onnx", "en2.onnx"):
        sink = _Sink()
        sp = PiperSpeaker({"en": en, "sw": "sw.onnx"}, sink)
        sp.speak("Hello there, how are you?", "sw")
        sp.speak("Habari yako? Mimi ni mzima sana, asante.", "en")
        assert sink.played == [rates[en], 24000]
    assert log == ["en.onnx", "sw.onnx", "en2.onnx", "sw.onnx"]


@pytest.mark.skipif(not (TTS / "en_US-lessac-medium.onnx").exists(), reason="voice models not installed")
@pytest.mark.parametrize("name", ["en_US-lessac-medium", "sw_CD-lanfrica-medium"])
def test_real_voice_output_rate_matches_its_json_config(name):
    cfg = json.loads((TTS / f"{name}.onnx.json").read_text(encoding="utf-8"))["audio"]["sample_rate"]
    sink = _Sink()
    key = "sw" if name.startswith("sw") else "en"
    sp = PiperSpeaker({"en": TTS / "en_US-lessac-medium.onnx", "sw": TTS / "sw_CD-lanfrica-medium.onnx"}, sink)
    sp.speak("Habari yako? Mimi ni mzima sana, asante." if key == "sw" else "Hello there, how are you today?")
    assert sink.played == [cfg]


def test_english_voice_setting_validated_and_falls_back(tmp_path):
    assert Settings().english_voice == DEFAULT_EN
    for bad in ("../x", "en_US-x-medium.onnx", "sw_CD-lanfrica-medium", "en_US-lessac-medium\\..", "", "C:\\x"):
        with pytest.raises(Exception):
            Settings(english_voice=bad)
    (tmp_path / f"{DEFAULT_EN}.onnx").write_bytes(b"x")
    (tmp_path / "en_GB-alan-medium.onnx").write_bytes(b"x")
    assert english_voice_path(tmp_path, "en_GB-alan-medium").name == f"{DEFAULT_EN}.onnx"  # no .json -> default
    (tmp_path / "en_GB-alan-medium.onnx.json").write_text("{}")
    assert english_voice_path(tmp_path, "en_GB-alan-medium").name == "en_GB-alan-medium.onnx"
    assert english_voice_path(tmp_path, "en_US-nothere-medium").name == f"{DEFAULT_EN}.onnx"


@pytest.mark.parametrize("setting,expected", [("en", "en"), ("sw", None)])
def test_stt_is_not_forced_to_swahili(setting, expected):
    from core.bus import EventBus
    from security.estop import SystemControl
    from tests.test_voice_service import SPEECH
    from voice.audio_io import ArraySource
    from voice.service import VoiceService
    from voice.stt import FakeTranscriber
    from voice.tts import FakeSpeaker, GatedSpeaker
    from voice.vad import Endpointer
    bus = EventBus(); stt = FakeTranscriber("hello")
    svc = VoiceService(bus, SystemControl(bus), lambda: ArraySource(SPEECH), Endpointer(lambda f: 1.0 if f.any() else 0.0),
                       stt, GatedSpeaker(FakeSpeaker()), language=setting)
    svc.start_listening(); svc.begin_capture(blocking=True)
    assert stt.calls and stt.calls[0][1] == expected
