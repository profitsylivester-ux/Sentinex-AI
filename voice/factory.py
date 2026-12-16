"""Builds the real VoiceService from models under D:\\Sentinex\\models.
Models load lazily on first use; nothing touches the mic until push-to-talk."""

from __future__ import annotations

from pathlib import Path

from voice.devices import MicSource, SpeakerSink
from voice.service import VoiceService
from voice.stt import FasterWhisperTranscriber
from voice.tts import GatedSpeaker, PiperSpeaker
from voice.vad import Endpointer, SileroVad


def build_voice_service(ctx) -> VoiceService | None:
    m = ctx.base / "models"
    needed = [m / "vad/silero_vad.onnx", m / "tts/en_US-lessac-medium.onnx", m / "stt/faster-whisper-small"]
    if not all(p.exists() for p in needed):
        return None
    voices = {"en": m / "tts/en_US-lessac-medium.onnx"}
    if (m / "tts/sw_CD-lanfrica-medium.onnx").exists():
        voices["sw"] = m / "tts/sw_CD-lanfrica-medium.onnx"
    vad = SileroVad(needed[0])
    return VoiceService(
        ctx.bus, ctx.control, MicSource, Endpointer(vad.prob),
        FasterWhisperTranscriber(needed[2]),
        GatedSpeaker(PiperSpeaker(voices, SpeakerSink())),
        language=ctx.settings.language)
