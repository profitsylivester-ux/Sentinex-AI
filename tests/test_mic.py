import os
from pathlib import Path

import numpy as np
import pytest

from core.intent import format_result, parse_intent
from core.settings import Settings
from core.types import Origin, UserRequest
from tests.test_actions import rig, act  # noqa: F401
from tools.mic_tools import MicTest
from voice.mic import InputDevice, analyse_levels, choose_microphone, describe_levels

D = InputDevice
# The real device list of this PC (names shortened by MME to 31 characters)
DEVICES = [
    D(0, "Microsoft Sound Mapper - Input", "MME", 2, 44100), D(1, "Line 1 (Virtual Audio Cable)", "MME", 8, 44100),
    D(2, "Microphone Array (Intel\ufffd Smart ", "MME", 4, 44100), D(7, "Primary Sound Capture Driver", "Windows DirectSound", 2, 44100),
    D(9, "Microphone Array (Intel\ufffd Smart Sound Technology for Digital Microphones)", "Windows DirectSound", 4, 44100),
    D(17, "Microphone Array (Intel\ufffd Smart Sound Technology for Digital Microphones)", "Windows WASAPI", 2, 48000),
    D(18, "Line 1 (Virtual Audio Cable)", "Windows WASAPI", 2, 48000), D(27, "Stereo Mix (Realtek HD Audio Stereo input)", "Windows WDM-KS", 2, 48000),
    D(28, "Mic in at rear panel (black) (Mic in at rear panel (black))", "Windows WDM-KS", 2, 44100),
]


def test_device_kinds():
    k = {d.index: d.kind for d in DEVICES}
    assert k[1] == k[18] == k[27] == "virtual/loopback" and k[2] == k[9] == k[28] == "microphone" and k[0] == "unknown"


def test_automatic_skips_a_virtual_cable_default():
    c = choose_microphone("", DEVICES, default_index=1)       # exactly this PC's situation
    assert c.index == 2 and "virtual/loopback" in c.reason and "first real microphone" in c.reason


def test_automatic_keeps_a_real_default():
    assert choose_microphone("", DEVICES, 2).index == 2
    assert choose_microphone("", DEVICES, 0).index == 0       # sound mapper is left to Windows


def test_explicit_default_is_honoured_even_if_virtual():
    assert choose_microphone("default", DEVICES, 1).index == 1


@pytest.mark.parametrize("name,idx", [("Microphone Array", 2), ("microphone array (intel", 2), ("mic in at rear", 28)])
def test_choice_by_name_prefers_mme(name, idx):
    assert choose_microphone(name, DEVICES, 1).index == idx


def test_unknown_name_falls_back_to_automatic():
    c = choose_microphone("Blue Yeti", DEVICES, 1)
    assert c.index == 2 and "not found" in c.reason


def test_a_virtual_device_cannot_be_picked_by_name():
    assert choose_microphone("Virtual Audio Cable", DEVICES, 2).index == 2
    assert choose_microphone("Stereo Mix", DEVICES, 2).index == 2


def test_no_devices_or_only_virtual():
    assert choose_microphone("", [], None).device is None
    only = [DEVICES[1]]
    assert choose_microphone("", only, 1).index == 1 and "no real microphone" in choose_microphone("", only, 1).reason


def test_settings_validation():
    assert Settings().microphone == ""
    assert Settings(microphone="Microphone Array").microphone == "Microphone Array"
    for bad in ("x\x00y", "a\nb", "x" * 121):
        with pytest.raises(Exception):
            Settings(microphone=bad)


# ---- level analysis with generated audio
SR = 16000


def _t(sec): return np.arange(int(SR * sec)) / SR


def tone(sec=3, f=440, amp=0.3): return (amp * np.sin(2 * np.pi * f * _t(sec)) * 32767).astype(np.int16)


def one_burst():  # what the virtual cable plays: ~0.5 s of sound inside 3 s of silence
    x = np.zeros(3 * SR, dtype=np.float32); n = int(0.55 * SR)
    x[int(0.65 * SR):int(0.65 * SR) + n] = 0.47 * np.sin(2 * np.pi * 300 * _t(0.55)) * np.hanning(n) ** 0.2
    return (x * 32767).astype(np.int16)


def syllables(n=5, sec=3):
    rng = np.random.default_rng(1); x = np.zeros(int(SR * sec), dtype=np.float32)
    for i in range(n):
        s = int((0.2 + i * sec / (n + 0.5)) * SR); m = int(0.25 * SR)
        x[s:s + m] += (rng.standard_normal(m) * 0.1 + 0.2 * np.sin(2 * np.pi * (120 + 30 * i) * _t(0.25))) * np.hanning(m)
    return (x * 32767).astype(np.int16)


def test_silence_and_very_quiet_are_silent():
    assert analyse_levels(np.zeros(3 * SR, np.int16))["verdict"] == "silent"
    quiet = (np.random.default_rng(0).standard_normal(3 * SR) * 0.001 * 32767).astype(np.int16)
    assert analyse_levels(quiet)["verdict"] == "silent"
    assert analyse_levels(np.zeros(10, np.int16))["verdict"] == "silent"


def test_steady_tone_is_not_speech_like():
    a = analyse_levels(tone())
    assert a["verdict"] == "not-speech-like" and a["bursts"] <= 1 and 0.28 < a["peak"] < 0.32


def test_single_smooth_burst_like_the_virtual_cable_is_not_speech_like():
    a = analyse_levels(one_burst())
    assert a["bursts"] == 1 and a["verdict"] == "not-speech-like" and 0.4 < a["peak"] < 0.5


def test_syllable_like_audio_is_speech_like():
    a = analyse_levels(syllables(5))
    assert a["bursts"] >= 4 and a["verdict"] == "speech-like"
    assert analyse_levels(syllables(2))["verdict"] == "maybe"


@pytest.mark.skipif(not Path(r"D:\Sentinex\models\tts\en_US-lessac-medium.onnx").exists(), reason="voice models not installed")
def test_real_synthesised_speech_is_speech_like():
    from voice.tts import PiperSpeaker

    class Sink:
        def play(s, a, r): s.a, s.r = a, r
        def stop(s): pass
    k = Sink(); PiperSpeaker({"en": r"D:\Sentinex\models\tts\en_US-lessac-medium.onnx"}, k).speak("One. Two. Three. Four. Five.")
    n = len(k.a)
    x = np.interp(np.linspace(0, n - 1, int(n * SR / k.r)), np.arange(n), k.a.astype(np.float32)).astype(np.int16)
    assert analyse_levels(x)["verdict"] == "speech-like"


def test_clipping_warning_and_description():
    a = analyse_levels(np.clip(tone(amp=2.0).astype(np.int32), -32768, 32767).astype(np.int16))
    assert a["clipping"] and "clipping" in describe_levels("X", a)
    assert "not your microphone" in describe_levels("Line 1 (virtual)", analyse_levels(one_burst()))
    assert "Nothing audible" in describe_levels("X", analyse_levels(np.zeros(SR, np.int16)))


def test_mic_test_tool_reports_and_keeps_nothing(rig, tmp_path, monkeypatch):
    rig.reg.register(MicTest(lambda: (syllables(5), "[2] Microphone Array (MME, microphone)")))
    before = {p for p in Path(rig.base).rglob("*") if p.is_file()}
    cwd_before = {p for p in Path.cwd().glob("*.wav")}
    r = rig.ex.execute(act("mic_test"))
    assert r.ok and "Speech-like variation is present" in r.data["text"] and r.data["verdict"] == "speech-like"
    assert "samples" not in r.data and not any(isinstance(v, (bytes, np.ndarray)) for v in r.data.values())
    assert {p for p in Path(rig.base).rglob("*") if p.is_file() and p.suffix in (".wav", ".raw", ".npy")} == {
        p for p in before if p.suffix in (".wav", ".raw", ".npy")}
    assert {p for p in Path.cwd().glob("*.wav")} == cwd_before


def test_mic_test_failure_is_reported_honestly(rig):
    def boom(): raise OSError("device busy")
    rig.reg.register(MicTest(boom))
    r = rig.ex.execute(act("mic_test"))
    assert not r.ok and "could not open the microphone" in r.error


def test_mic_test_not_allowed_from_remote_without_confirmation(rig):
    rig.reg.register(MicTest(lambda: (tone(), "x")))
    from core.types import Outcome
    assert rig.pol.evaluate(act("mic_test", origin=Origin.REMOTE)).outcome != Outcome.ALLOW


@pytest.mark.parametrize("phrase", ["mic test", "Mic test.", "microphone test", "test my mic", "test the microphone", "check my microphone", "please mic test"])
def test_mic_test_intent(phrase):
    a = parse_intent(UserRequest(text=phrase, origin=Origin.VOICE))
    assert a is not None and a.tool == "mic_test", phrase


def test_format():
    assert format_result("mic_test", True, {"text": "hello"}, None) == "hello"


def test_no_beep_or_earcon_code_exists():
    root = Path(__file__).resolve().parent.parent
    for f in list(root.glob("interface/*.py")) + list(root.glob("voice/*.py")) + [root / "sentinex.py"]:
        src = f.read_text(encoding="utf-8")
        for bad in ("winsound", "QSound", "QApplication.beep", "Beep(", "playsound"):
            assert bad not in src, (f.name, bad)
