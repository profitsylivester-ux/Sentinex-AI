"""Builds the real VoiceService from models under D:\\Sentinex\\models.
Models load lazily on first use; nothing touches the mic until push-to-talk."""

from __future__ import annotations

import logging
from pathlib import Path

from voice.devices import MicSource, SpeakerSink
from voice.mic import current_choice
from voice.service import VoiceService
from voice.stt import EnglishFirstTranscriber, FasterWhisperTranscriber
from voice.tts import GatedSpeaker, PiperSpeaker
from voice.vad import Endpointer, SileroVad


log = logging.getLogger("sentinex.voice")
DEFAULT_EN = "en_US-lessac-medium"
MULTI_STT = "faster-whisper-small"


def english_stt_dir(stt_dir: Path, name: str) -> Path:
    """models/stt/<name> if it is a complete model folder directly under models/stt, else the multilingual small model."""
    p = stt_dir / name
    if p.parent == stt_dir and (p / "model.bin").is_file() and (p / "config.json").is_file():
        return p
    if name != MULTI_STT:
        log.warning("English speech model %r not found; using %s", name, MULTI_STT)
    return stt_dir / MULTI_STT


def build_transcriber(stt_dir: Path, en_name: str):
    multi = FasterWhisperTranscriber(stt_dir / MULTI_STT)
    en_dir = english_stt_dir(stt_dir, en_name)
    if en_dir.name == MULTI_STT:
        return multi
    return EnglishFirstTranscriber(FasterWhisperTranscriber(en_dir), multi)


def english_voice_path(tts_dir: Path, name: str) -> Path:
    """models/tts/<name>.onnx if it exists (and its .json), else the default voice."""
    p = tts_dir / f"{name}.onnx"
    if p.is_file() and p.with_name(p.name + ".json").is_file() and p.parent == tts_dir:
        return p
    return tts_dir / f"{DEFAULT_EN}.onnx"


def mic_source_factory(setting: str):
    """A factory that re-checks the devices every time the mic opens (so unplugging/replugging works)."""
    def make() -> MicSource:
        try:
            choice = current_choice(setting)
        except Exception:
            log.exception("could not list audio inputs; using the system default")
            return MicSource(None)
        log.info("microphone: %s (%s)", choice.device.label() if choice.device else "system default", choice.reason)
        return MicSource(choice.index)
    return make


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
        ctx.bus, ctx.control, mic_source_factory(getattr(ctx.settings, "microphone", "")), Endpointer(vad.prob),
        build_transcriber(m / "stt", getattr(ctx.settings, "stt_model_en", MULTI_STT)),
        GatedSpeaker(PiperSpeaker(voices, SpeakerSink())),
        language=ctx.settings.language,
        debug_dir=(ctx.data_dir / "debug") if getattr(ctx.settings, "voice_debug", False) else None)
