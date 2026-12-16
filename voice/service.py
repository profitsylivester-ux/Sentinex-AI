"""VoiceService: ties state machine, audio source, VAD, STT and TTS together.

Input is push-to-talk: `begin_capture()` opens the mic until one utterance is
heard. Nothing is written to disk; audio lives in memory only. E-stop (or
`stop_listening`) closes the mic and silences speech immediately.
"""

from __future__ import annotations

import logging
import threading
from typing import Callable

import numpy as np

from core.bus import EventBus, Topics
from core.types import Event, Origin, UserRequest
from voice.audio_io import AudioSource
from voice.state import IllegalTransition, VoiceState as S, VoiceStateMachine
from voice.stt import Transcriber
from voice.tts import GatedSpeaker
from voice.vad import Endpointer

log = logging.getLogger("sentinex.voice")


class VoiceService:
    def __init__(self, bus: EventBus, control, source_factory: Callable[[], AudioSource],
                 endpointer: Endpointer, transcriber: Transcriber, speaker: GatedSpeaker,
                 language: str = "en") -> None:
        self._bus, self._control = bus, control
        self._make_source, self._ep = source_factory, endpointer
        self._stt, self._tts, self.language = transcriber, speaker, language
        self.sm = VoiceStateMachine(bus)
        self._source: AudioSource | None = None
        self._lock = threading.Lock()
        bus.subscribe(Topics.SYSTEM_ESTOP, lambda e: self.shutdown("estop"))

    @property
    def state(self) -> S:
        return self.sm.state

    # --- enable / disable
    def start_listening(self) -> bool:
        """Turn voice on (mic still closed until begin_capture). Refused during e-stop."""
        if self._control.stopped:
            return False
        self._tts.enable()  # spoken output unlocks the first time listening is enabled
        self.sm.go(S.IDLE, "enabled")
        return True

    def stop_listening(self) -> None:
        self.shutdown("stop")

    def shutdown(self, reason: str) -> None:
        with self._lock:
            src, self._source = self._source, None
        if src:
            src.close()
        self._tts.mute() if reason == "estop" else self._tts.stop()
        self._ep.reset()
        self.sm.force_off(reason)

    # --- capture (push-to-talk)
    def begin_capture(self, blocking: bool = False) -> bool:
        if self._control.stopped or self.state not in (S.IDLE, S.SPEAKING):
            return False
        if self.state == S.SPEAKING:
            self._tts.stop()
        self.sm.go(S.LISTENING, "push_to_talk")
        src = self._make_source()
        with self._lock:
            self._source = src
        if blocking:
            self._capture(src)
        else:
            threading.Thread(target=self._capture, args=(src,), daemon=True, name="voice-capture").start()
        return True

    def end_capture(self) -> None:
        """Push-to-talk released early: close the mic; no utterance is processed."""
        with self._lock:
            src, self._source = self._source, None
        if src:
            src.close()

    def _capture(self, src: AudioSource) -> None:
        utterance = None
        try:
            self._ep.reset()
            for frame in src.frames():
                utterance = self._ep.feed(frame)
                if utterance is not None:
                    break
        except Exception:
            log.exception("capture failed")
        finally:
            src.close()
            with self._lock:
                if self._source is src:
                    self._source = None
        if self.state != S.LISTENING:  # e-stop or stop arrived meanwhile
            return
        if utterance is None:
            self.sm.go(S.IDLE, "no_speech")
            return
        self.sm.go(S.THINKING, "utterance")
        self._finish(utterance)

    def _finish(self, utterance: np.ndarray) -> None:
        try:
            text = self._stt.transcribe(utterance, "en" if self.language == "en" else None).strip()  # "sw" = auto-detect, never force Swahili onto English speech
        except Exception:
            log.exception("transcription failed")
            text = ""
        if self.state != S.THINKING:
            return
        if not text:
            self.sm.go(S.IDLE, "empty_transcript")
            return
        self._bus.publish(Event(
            topic=Topics.REQUEST_RECEIVED,
            payload=UserRequest(text=text[:8000], origin=Origin.VOICE, language=self.language),
            source_module="voice.service"))

    def finish_turn(self) -> None:
        """Called when a reply is not going to be spoken: THINKING back to IDLE."""
        if self.state == S.THINKING:
            self.sm.go(S.IDLE, "turn_done")

    # --- speaking
    def speak(self, text: str, lang: str | None = None) -> bool:
        if self._control.stopped or self.state not in (S.IDLE, S.THINKING):
            return False
        self.sm.go(S.SPEAKING, "reply")
        ok = False
        try:
            ok = self._tts.speak(text, lang or self.language)
        except Exception:
            log.exception("speech failed")
        if self.state == S.SPEAKING:  # not interrupted by barge-in or e-stop
            self.sm.go(S.IDLE, "done")
        return ok

    def barge_in(self) -> bool:
        if self.state != S.SPEAKING:
            return False
        self._tts.stop()
        try:
            self.sm.go(S.LISTENING, "barge_in")
        except IllegalTransition:
            return False
        return True
