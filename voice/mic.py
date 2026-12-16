"""Microphone selection and a local level check. Hardware access is in `query_inputs` / `record_seconds` only;
everything else is pure logic so it can be tested. Audio is analysed in memory and never written to disk."""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

SAMPLE_RATE = 16_000
# Names of virtual cables, loopbacks and mixers: they carry whatever other programs play, not your voice.
_VIRTUAL = re.compile(r"virtual|cable|stereo mix|loopback|vb-?audio|voicemeeter|what u hear|wave out|monitor|s/pdif", re.I)
_MIC = re.compile(r"micro?phone|\bmic\b|headset|array", re.I)
_API_ORDER = ("MME", "Windows DirectSound")  # these accept 16 kHz; WASAPI/WDM-KS often do not


@dataclass(frozen=True)
class InputDevice:
    index: int
    name: str
    api: str
    channels: int
    rate: float

    @property
    def kind(self) -> str:
        if _VIRTUAL.search(self.name):
            return "virtual/loopback"
        return "microphone" if _MIC.search(self.name) else "unknown"

    def label(self) -> str:
        return f"[{self.index}] {self.name.strip()} ({self.api}, {self.rate:.0f} Hz, {self.kind})"


def query_inputs() -> tuple[list[InputDevice], int | None]:
    """All input devices and the system default input index (None if there is none)."""
    import sounddevice as sd
    apis = sd.query_hostapis()
    out = [InputDevice(i, d["name"], apis[d["hostapi"]]["name"], d["max_input_channels"], d["default_samplerate"])
           for i, d in enumerate(sd.query_devices()) if d["max_input_channels"] > 0]
    default = sd.default.device[0]
    return out, (default if isinstance(default, int) and default >= 0 else None)


@dataclass(frozen=True)
class MicChoice:
    device: InputDevice | None   # None = let the system decide
    reason: str

    @property
    def index(self) -> int | None:
        return self.device.index if self.device else None


def _rank(d: InputDevice) -> int:
    return _API_ORDER.index(d.api) if d.api in _API_ORDER else len(_API_ORDER)


def choose_microphone(setting: str, devices: list[InputDevice], default_index: int | None) -> MicChoice:
    """setting: "" = automatic, "default" = exactly the system default, otherwise part of a device name.
    A name that matches nothing falls back to automatic. Automatic keeps the system default unless it is a
    virtual cable/loopback, in which case the first real microphone is used."""
    by_index = {d.index: d for d in devices}
    default = by_index.get(default_index) if default_index is not None else None
    s = (setting or "").strip()
    if s.lower() == "default":
        return MicChoice(default, "system default (chosen in settings)")
    note = ""
    if s:
        hits = sorted((d for d in devices if s.lower() in d.name.lower() and d.kind != "virtual/loopback"), key=_rank)
        if hits:
            return MicChoice(hits[0], f"chosen in settings: {s!r}")
        note = f"microphone {s!r} not found, using automatic choice; "
    if default and default.kind != "virtual/loopback":
        return MicChoice(default, note + "system default")
    real = sorted((d for d in devices if d.kind == "microphone" and d.channels > 0), key=lambda d: (_rank(d), d.index))
    if real:
        why = f"system default is {default.name.strip()!r} (a {default.kind} device)" if default else "no system default"
        return MicChoice(real[0], note + why + "; using the first real microphone")
    return MicChoice(default, note + "no real microphone found; using the system default")


def current_choice(setting: str) -> MicChoice:
    devices, default = query_inputs()
    return choose_microphone(setting, devices, default)


def record_seconds(device: int | None, seconds: float = 3.0) -> np.ndarray:
    """Record from the device into memory (16 kHz mono int16). Nothing is saved."""
    import sounddevice as sd
    x = sd.rec(int(SAMPLE_RATE * seconds), samplerate=SAMPLE_RATE, channels=1, dtype="int16", device=device)
    sd.wait()
    return x[:, 0].copy()


def analyse_levels(samples: np.ndarray) -> dict:
    """Peak, RMS and the number of separate energy bursts (syllable-like dips between loud parts).
    Speech has several bursts in 3 seconds when you count out loud; a tone, hum or one played sound has 0-1."""
    x = samples.astype(np.float32)
    if x.dtype != np.float32 or abs(x).max(initial=0) > 1.5:
        x = x / 32768.0
    if len(x) < 320:
        return {"peak": 0.0, "rms": 0.0, "peak_db": -120.0, "rms_db": -120.0, "bursts": 0, "verdict": "silent"}
    peak, rms = float(abs(x).max()), float(np.sqrt((x ** 2).mean()))
    env = np.sqrt((x[: len(x) // 320 * 320].reshape(-1, 320) ** 2).mean(1))  # 20 ms frames
    db = lambda v: round(20 * np.log10(max(v, 1e-6)), 1)
    out = {"peak": round(peak, 3), "rms": round(rms, 4), "peak_db": db(peak), "rms_db": db(rms), "bursts": 0}
    if peak < 0.01:
        out["verdict"] = "silent"          # below -40 dBFS: nothing audible reached the input
        return out
    e = env / env.max()
    bursts, active = 0, False
    for v in e:
        if not active and v > 0.45:
            bursts, active = bursts + 1, True
        elif active and v < 0.2:
            active = False
    out["bursts"] = bursts
    out["clipping"] = bool(peak > 0.99)
    out["verdict"] = "speech-like" if bursts >= 3 else "maybe" if bursts == 2 else "not-speech-like"
    return out


def describe_levels(label: str, a: dict) -> str:
    head = f"Mic test on {label}: peak {a['peak']} ({a['peak_db']} dBFS), RMS {a['rms']} ({a['rms_db']} dBFS), {a['bursts']} energy bursts."
    tail = {
        "silent": "Nothing audible reached this input. Check the device choice, the mute switch and the Windows privacy setting for microphones.",
        "speech-like": "Speech-like variation is present, so this input is carrying a changing signal like a voice.",
        "maybe": "Only 2 bursts: say it again, counting out loud \"one two three four five\" while it records.",
        "not-speech-like": "No speech-like variation: the signal is smooth or a single sound. If you were counting out loud, this input is not your microphone (a virtual cable or loopback plays a fixed sound).",
    }[a["verdict"]]
    return head + " " + tail + (" The level is clipping; lower the input volume." if a.get("clipping") else "")
