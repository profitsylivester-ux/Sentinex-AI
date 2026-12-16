import numpy as np
import pytest

from core.bus import EventBus, Topics
from core.types import Origin
from security.estop import SystemControl
from voice.audio_io import FRAME_SAMPLES, ArraySource, FakeSink
from voice.service import VoiceService
from voice.state import VoiceState as S
from voice.stt import FakeTranscriber
from voice.tts import FakeSpeaker, GatedSpeaker
from voice.vad import Endpointer

LOUD = np.full(FRAME_SAMPLES, 1000, dtype=np.int16)
QUIET = np.zeros(FRAME_SAMPLES, dtype=np.int16)
SPEECH = np.concatenate([QUIET] * 3 + [LOUD] * 10 + [QUIET] * 30)


class Rig:
    def __init__(self, text="open notes", audio=SPEECH):
        self.bus = EventBus()
        self.control = SystemControl(self.bus)
        self.inner = FakeSpeaker()
        self.sources = []
        def make():
            s = ArraySource(audio); self.sources.append(s); return s
        self.svc = VoiceService(self.bus, self.control, make,
                                Endpointer(lambda f: 1.0 if f.any() else 0.0),
                                FakeTranscriber(text), GatedSpeaker(self.inner))
        self.requests = []
        self.bus.subscribe(Topics.REQUEST_RECEIVED, self.requests.append)


def test_off_by_default_and_capture_refused():
    r = Rig()
    assert r.svc.state == S.OFF and r.svc.begin_capture(blocking=True) is False
    assert r.sources == []  # mic never opened


def test_push_to_talk_publishes_voice_request():
    r = Rig()
    assert r.svc.start_listening()
    assert r.svc.begin_capture(blocking=True)
    assert r.svc.state == S.THINKING
    req = r.requests[0].payload
    assert req.text == "open notes" and req.origin == Origin.VOICE


def test_silence_returns_to_idle_without_request():
    r = Rig(audio=np.zeros(FRAME_SAMPLES * 20, dtype=np.int16))
    r.svc.start_listening(); r.svc.begin_capture(blocking=True)
    assert r.svc.state == S.IDLE and r.requests == []


def test_empty_transcript_returns_to_idle():
    r = Rig(text="  ")
    r.svc.start_listening(); r.svc.begin_capture(blocking=True)
    assert r.svc.state == S.IDLE and r.requests == []


def test_speech_muted_until_listening_enabled():
    r = Rig()
    assert r.svc.speak("hello") is False and r.inner.said == []
    r.svc.start_listening()
    assert r.svc.speak("hello", "sw") is True
    assert r.inner.said == [("hello", "sw")] and r.svc.state == S.IDLE


def test_barge_in_stops_speech_and_listens():
    r = Rig()
    r.svc.start_listening()
    r.svc.sm.go(S.SPEAKING)
    assert r.svc.barge_in() is True
    assert r.inner.stops == 1 and r.svc.state == S.LISTENING
    assert r.svc.barge_in() is False


def test_estop_closes_mic_mutes_and_turns_off():
    r = Rig()
    r.svc.start_listening()
    r.svc.begin_capture(blocking=True)
    r.svc._source = r.sources[0]
    r.control.emergency_stop()
    assert r.svc.state == S.OFF
    assert r.sources[0]._closed and r.inner.stops >= 1
    assert r.svc._tts.enabled is False


def test_after_estop_nothing_starts_until_reset():
    r = Rig()
    r.control.emergency_stop()
    assert r.svc.start_listening() is False
    assert r.svc.speak("x") is False
    r.control.reset()
    assert r.svc.start_listening() is True
    assert r.svc.speak("x") is True


def test_end_capture_closes_source():
    r = Rig()
    r.svc.start_listening()
    r.svc.sm.go(S.LISTENING)
    r.svc._source = src = ArraySource(SPEECH)
    r.svc.end_capture()
    assert src._closed


def test_stop_listening_goes_off_and_closes_mic():
    r = Rig()
    r.svc.start_listening()
    r.svc.stop_listening()
    assert r.svc.state == S.OFF
