"""VoiceService: ties state machine, audio source, VAD, STT and TTS together.

Input is push-to-talk: `begin_capture()` opens the mic until one utterance is
heard. Audio lives in memory only; the single exception is the opt-in debug option (off by default) that
overwrites data/debug/last_capture.wav with the latest capture. E-stop (or
`stop_listening`) closes the mic and silences speech immediately.
"""

from __future__ import annotations

import logging
import threading
import wave
from pathlib import Path
from typing import Callable

import numpy as np

from core.bus import EventBus, Topics
from core.types import Event, Origin, UserRequest
from voice.audio_io import SAMPLE_RATE, AudioSource
from voice.state import IllegalTransition, VoiceState as S, VoiceStateMachine
from voice.stt import Transcriber, looks_like_prompt_echo
from voice.tts import GatedSpeaker
from voice.vad import Endpointer

log = logging.getLogger("sentinex.voice")

PAD_MS = 300  # silence added before and after every capture: Whisper clips words that touch the edges


def pad_utterance(samples: np.ndarray, ms: int = PAD_MS) -> np.ndarray:
    pad = np.zeros(SAMPLE_RATE * ms // 1000, dtype=np.int16)
    return np.concatenate([pad, samples.astype(np.int16), pad])


def save_last_capture(path: Path, samples: np.ndarray) -> None:
    """Debug only: the one most recent capture, overwritten each time (16 kHz mono 16-bit WAV)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SAMPLE_RATE)
        w.writeframes(samples.astype(np.int16).tobytes())
    tmp.replace(path)


class VoiceService:
    def __init__(self, bus: EventBus, control, source_factory: Callable[[], AudioSource],
                 endpointer: Endpointer, transcriber: Transcriber, speaker: GatedSpeaker,
                 language: str = "en", debug_dir: Path | None = None) -> None:
        self._debug_dir = Path(debug_dir) if debug_dir else None  # None = debug capture OFF (default)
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
        audio = pad_utterance(utterance)
        if self._debug_dir:
            try:
                save_last_capture(self._debug_dir / "last_capture.wav", audio)
            except OSError:
                log.exception("could not save debug capture")
        try:
            tr = self._stt.transcribe_detailed(audio, "en" if self.language == "en" else None)  # "sw" = auto-detect, never force Swahili onto English speech
            text = tr.text.strip()
        except Exception:
            log.exception("transcription failed")
            tr, text = None, ""
        if text and looks_like_prompt_echo(text):
            log.warning("dropped a transcript that only repeats the recogniser's command hint")
            text = ""
        if self._debug_dir:  # transcript text is logged ONLY while debug is on; never any audio content
            log.info("voice debug: capture %.2fs (%d samples padded) -> transcript %r logprob=%s no_speech=%s",
                     len(audio) / SAMPLE_RATE, len(audio), text, getattr(tr, "avg_logprob", None), getattr(tr, "no_speech_prob", None))
        if self.state != S.THINKING:
            return
        if not text:
            self.sm.go(S.IDLE, "empty_transcript")
            return
        self._bus.publish(Event(
            topic=Topics.REQUEST_RECEIVED,
            payload=UserRequest(text=text[:8000], origin=Origin.VOICE, language=self.language,
                                stt_logprob=getattr(tr, "avg_logprob", None), stt_no_speech=getattr(tr, "no_speech_prob", None)),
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
        if self._debug_dir:  # opt-in (voice_debug): what exactly was handed to the speaker
            log.info("voice debug: speaking %r", text[:300])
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
