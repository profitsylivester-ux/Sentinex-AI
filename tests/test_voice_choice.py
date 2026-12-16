import json
from pathlib import Path

import numpy as np
import pytest

from core.settings import Settings
from voice.factory import DEFAULT_EN, english_voice_path
from voice.lang import looks_swahili
from voice.tts import GAP_MS, LEAD_SILENCE_MS, PiperSpeaker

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


# ---- Phase: hearing and speaking fixes
import wave

from voice.service import PAD_MS, VoiceService, pad_utterance, save_last_capture
from voice.stt import COMMAND_HINT, COMMAND_WORDS, FakeTranscriber, looks_like_prompt_echo
from voice.tts import TAIL_SILENCE_MS


def test_speaker_appends_trailing_silence_and_keeps_voice_audio_intact(monkeypatch):
    import piper
    monkeypatch.setattr(piper.PiperVoice, "load", staticmethod(lambda p: _Voice(22050, "en", [])))
    sink = _Sink()
    got = []
    sink.play = lambda audio, rate: got.append((audio, rate))
    PiperSpeaker({"en": "en.onnx"}, sink).speak("Hello there")
    audio, rate = got[0]
    tail, lead = rate * TAIL_SILENCE_MS // 1000, rate * LEAD_SILENCE_MS // 1000
    assert TAIL_SILENCE_MS >= 250 and len(audio) == lead + 100 + tail and not audio[-tail:].any() and not audio[:lead].any() and audio.dtype == np.int16


def test_pad_utterance_adds_300ms_each_side():
    x = np.full(1000, 7, dtype=np.int16)
    y = pad_utterance(x)
    n = 16000 * PAD_MS // 1000
    assert PAD_MS == 300 and len(y) == 1000 + 2 * n and not y[:n].any() and not y[-n:].any() and (y[n:n + 1000] == 7).all()


def _service(tmp_path, debug, text="my tasks"):
    from core.bus import EventBus
    from security.estop import SystemControl
    from tests.test_voice_service import SPEECH
    from voice.audio_io import ArraySource
    from voice.tts import FakeSpeaker, GatedSpeaker
    from voice.vad import Endpointer
    bus = EventBus(); stt = FakeTranscriber(text); reqs = []
    from core.bus import Topics
    bus.subscribe(Topics.REQUEST_RECEIVED, reqs.append)
    svc = VoiceService(bus, SystemControl(bus), lambda: ArraySource(SPEECH), Endpointer(lambda f: 1.0 if f.any() else 0.0),
                       stt, GatedSpeaker(FakeSpeaker()), debug_dir=(tmp_path / "debug") if debug else None)
    return svc, stt, reqs


def test_recogniser_receives_padded_audio(tmp_path):
    svc, stt, _ = _service(tmp_path, False)
    svc.start_listening(); svc.begin_capture(blocking=True)
    n_in, _lang = stt.calls[0]
    assert n_in >= 2 * 4800 + 1000    # padded both sides


def test_debug_capture_off_by_default_writes_nothing(tmp_path):
    svc, _, _ = _service(tmp_path, False)
    svc.start_listening(); svc.begin_capture(blocking=True)
    assert not (tmp_path / "debug").exists()
    assert Settings().voice_debug is False


def test_debug_capture_keeps_only_the_last_capture_from_generated_audio(tmp_path, caplog):
    import logging
    svc, stt, _ = _service(tmp_path, True)
    caplog.set_level(logging.INFO, logger="sentinex.voice")
    svc.start_listening(); svc.begin_capture(blocking=True)
    f = tmp_path / "debug" / "last_capture.wav"
    with wave.open(str(f)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2)
        first = w.readframes(w.getnframes())
    assert len(first) // 2 == stt.calls[0][0]                     # exactly what the recogniser got
    svc.finish_turn()
    svc.begin_capture(blocking=True)
    assert [p.name for p in (tmp_path / "debug").iterdir()] == ["last_capture.wav"]   # overwritten, not accumulated
    msgs = " ".join(r.getMessage() for r in caplog.records)
    assert "transcript 'my tasks'" in msgs and "RIFF" not in msgs   # text only, no audio bytes
    save_last_capture(tmp_path / "x" / "y.wav", np.zeros(10, dtype=np.int16))
    assert not list((tmp_path / "x").glob("*.tmp"))


def test_no_transcript_in_log_when_debug_off(tmp_path, caplog):
    import logging
    svc, _, _ = _service(tmp_path, False, text="secret words")
    caplog.set_level(logging.DEBUG, logger="sentinex.voice")
    svc.start_listening(); svc.begin_capture(blocking=True)
    assert "secret words" not in " ".join(r.getMessage() for r in caplog.records)


def test_prompt_echo_is_dropped_but_real_commands_pass(tmp_path):
    assert looks_like_prompt_echo(COMMAND_HINT) and looks_like_prompt_echo(", ".join(COMMAND_WORDS[:5]))
    for ok in ("my tasks", "remind me to call Ann", "open notepad", "agenda tomorrow", "my reminders", ""):
        assert not looks_like_prompt_echo(ok)
    svc, _, reqs = _service(tmp_path, False, text=COMMAND_HINT)
    svc.start_listening(); svc.begin_capture(blocking=True)
    assert reqs == []                                   # nothing runs from a hallucinated hint


def test_recogniser_is_configured_without_carried_context():
    import inspect
    from voice.stt import FasterWhisperTranscriber
    src = inspect.getsource(FasterWhisperTranscriber.transcribe_detailed)
    assert "condition_on_previous_text=False" in src and "initial_prompt=self._prompt" in src
    assert FasterWhisperTranscriber("x")._prompt in (COMMAND_HINT, None)


@pytest.mark.parametrize("said,tool", [
    ("My tasks.", "list_tasks"), ("my task", "list_tasks"), ("My task list!", "list_tasks"), ("Sentinex, my tasks.", "list_tasks"),
    ("hey Sentinex my reminders", "list_reminders"), ("My reminder.", "list_reminders"), ("Status.", "system_status"),
    ("Agenda, tomorrow.", "read_agenda"), ("  agenda   this   week ", "read_agenda"), ("Open Notepad.", "open_app"),
    ("Remind me to stretch in 5 minutes.", "add_reminder"), ("Remember that my dog is Biscuit.", "remember")])
def test_spoken_forms_are_normalised_before_matching(said, tool):
    from core.intent import parse_intent
    from core.types import Origin, UserRequest
    a = parse_intent(UserRequest(text=said, origin=Origin.VOICE))
    assert a is not None and a.tool == tool, said


def test_normalise_keeps_inner_text():
    from core.intent import normalise
    assert normalise("  Sentinex, Remember that I like tea, coffee. ") == "Remember that I like tea, coffee"
    assert normalise('read "D:\\my dir\\a.txt"') == 'read "D:\\my dir\\a.txt"'


# ---------- English speech model choice (stt_model_en)
def _model_dir(root, name, complete=True):
    d = root / name
    d.mkdir(parents=True)
    (d / "config.json").write_text("{}", encoding="utf-8")
    if complete:
        (d / "model.bin").write_bytes(b"x")
    return d


def test_stt_setting_default_and_validation():
    from core.settings import Settings
    assert Settings().stt_model_en == "faster-whisper-small.en"
    for bad in ("../x", "C:\\x", "faster-whisper-small/..", "other", "faster-whisper-", "a b"):
        with pytest.raises(Exception):
            Settings(stt_model_en=bad)


def test_english_stt_dir_choice_and_fallback(tmp_path):
    from voice.factory import english_stt_dir
    _model_dir(tmp_path, "faster-whisper-small"); _model_dir(tmp_path, "faster-whisper-small.en")
    _model_dir(tmp_path, "faster-whisper-broken", complete=False)
    assert english_stt_dir(tmp_path, "faster-whisper-small.en").name == "faster-whisper-small.en"
    assert english_stt_dir(tmp_path, "faster-whisper-small").name == "faster-whisper-small"      # user switched back
    assert english_stt_dir(tmp_path, "faster-whisper-missing").name == "faster-whisper-small"    # not installed -> fallback
    assert english_stt_dir(tmp_path, "faster-whisper-broken").name == "faster-whisper-small"     # incomplete -> fallback
    assert english_stt_dir(tmp_path, "faster-whisper-..").name == "faster-whisper-small"         # never leaves models/stt


def test_build_transcriber_picks_router_only_when_english_model_present(tmp_path):
    from voice.factory import build_transcriber
    from voice.stt import EnglishFirstTranscriber, FasterWhisperTranscriber
    _model_dir(tmp_path, "faster-whisper-small")
    assert type(build_transcriber(tmp_path, "faster-whisper-small.en")) is FasterWhisperTranscriber  # fallback, no router
    _model_dir(tmp_path, "faster-whisper-small.en")
    assert isinstance(build_transcriber(tmp_path, "faster-whisper-small.en"), EnglishFirstTranscriber)
    assert type(build_transcriber(tmp_path, "faster-whisper-small")) is FasterWhisperTranscriber    # switched back


def test_router_uses_english_model_for_en_and_multilingual_for_sw_or_swahili_text():
    from voice.stt import EnglishFirstTranscriber, FakeTranscriber
    import numpy as np
    a = np.zeros(1600, dtype=np.int16)
    en, multi = FakeTranscriber("my tasks"), FakeTranscriber("habari yako")
    r = EnglishFirstTranscriber(en, multi)
    assert r.transcribe_detailed(a, "en").text == "my tasks" and en.calls and not multi.calls
    assert r.transcribe_detailed(a, None).text == "habari yako" and len(multi.calls) == 1       # sw / auto-detect
    en2, multi2 = FakeTranscriber("hapa na pale sasa"), FakeTranscriber("habari yako sana")
    r2 = EnglishFirstTranscriber(en2, multi2)
    assert r2.transcribe_detailed(a, "en").text == "habari yako sana" and multi2.calls          # English model text looks Swahili


# ---------- multi-line replies are spoken completely, in order, in one clip
class _MarkVoice:
    """Each line's audio is a block of a distinct constant so order can be checked."""
    def __init__(self, texts): self.texts = texts
    def synthesize(self, text):
        self.texts.append(text)
        return [type("C", (), {"audio_int16_array": np.full(100, len(self.texts), dtype=np.int16), "sample_rate": 22050})()]


def test_every_line_is_spoken_in_order_in_one_play_call(monkeypatch):
    import piper
    texts, got = [], []
    monkeypatch.setattr(piper.PiperVoice, "load", staticmethod(lambda p: _MarkVoice(texts)))
    sink = _Sink(); sink.play = lambda audio, rate: got.append((audio, rate))
    PiperSpeaker({"en": "en.onnx"}, sink).speak("First line\n\n[open] Second line\n  \nThird line")
    assert texts == ["First line", "[open] Second line", "Third line"]          # blank lines skipped, nothing dropped
    assert len(got) == 1                                                       # ONE clip: no later clip can cut an earlier one
    audio, rate = got[0]
    nz = audio[audio != 0]
    assert list(dict.fromkeys(nz.tolist())) == [1, 2, 3]                       # played in order
    gap = rate * GAP_MS // 1000
    first_end = int(np.where(audio == 1)[0][-1]); second_start = int(np.where(audio == 2)[0][0])
    assert second_start - first_end - 1 == gap                                 # a pause between lines
    assert not audio[:rate * LEAD_SILENCE_MS // 1000].any()                    # silence before the first word


def test_real_voice_speaks_both_task_lines():
    """Real Piper + real speech recogniser: the first line must be audible, not only the last."""
    from pathlib import Path
    from voice.stt import FasterWhisperTranscriber
    root = Path(__file__).resolve().parent.parent / "models"
    if not (root / "stt/faster-whisper-small.en/model.bin").exists() or not (root / "tts/en_US-lessac-medium.onnx").exists():
        pytest.skip("models not installed")
    from core.speech import speech_for
    text = speech_for("list_tasks", True, {"tasks": [{"status": "open", "text": "Buy milk", "due": None},
                                                    {"status": "open", "text": "Finish Sentinex tests", "due": None}]}, None, "")
    got = {}
    class Cap:
        def play(self, a, r): got["a"], got["r"] = a, r
        def stop(self): pass
    PiperSpeaker({"en": str(root / "tts/en_US-lessac-medium.onnx")}, Cap()).speak(text)
    a = np.interp(np.linspace(0, len(got["a"]) - 1, int(len(got["a"]) * 16000 / got["r"])), np.arange(len(got["a"])),
                  got["a"].astype(np.float32)).astype(np.int16)
    heard = FasterWhisperTranscriber(root / "stt/faster-whisper-small.en", initial_prompt=None).transcribe(a, "en").lower()
    assert "milk" in heard and "finish" in heard and "task" in heard, heard
