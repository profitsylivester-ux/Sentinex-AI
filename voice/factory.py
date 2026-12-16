"""Builds the real VoiceService from models under D:\\Sentinex\\models.
Models load lazily on first use; nothing touches the mic until push-to-talk."""

from __future__ import annotations

from pathlib import Path

from voice.devices import MicSource, SpeakerSink
from voice.service import VoiceService
from voice.stt import FasterWhisperTranscriber
from voice.tts import GatedSpeaker, PiperSpeaker
from voice.vad import Endpointer, SileroVad


DEFAULT_EN = "en_US-lessac-medium"


def english_voice_path(tts_dir: Path, name: str) -> Path:
    """models/tts/<name>.onnx if it exists (and its .json), else the default voice."""
    p = tts_dir / f"{name}.onnx"
    if p.is_file() and p.with_name(p.name + ".json").is_file() and p.parent == tts_dir:
        return p
    return tts_dir / f"{DEFAULT_EN}.onnx"


def build_voice_service(ctx) -> VoiceService | None:
    m = ctx.base / "models"
    needed = [m / "vad/silero_vad.onnx", m / "tts/en_US-lessac-medium.onnx", m / "stt/faster-whisper-small"]
    if not all(p.exists() for p in needed):
        return None
    voices = {"en": english_voice_path(m / "tts", getattr(ctx.settings, "english_voice", DEFAULT_EN))}
    if (m / "tts/sw_CD-lanfrica-medium.onnx").exists():
        voices["sw"] = m / "tts/sw_CD-lanfrica-medium.onnx"
    vad = SileroVad(needed[0])
    return VoiceService(
        ctx.bus, ctx.control, MicSource, Endpointer(vad.prob),
        FasterWhisperTranscriber(needed[2]),
        GatedSpeaker(PiperSpeaker(voices, SpeakerSink())),
        language=ctx.settings.language,
        debug_dir=(ctx.data_dir / "debug") if getattr(ctx.settings, "voice_debug", False) else None)
