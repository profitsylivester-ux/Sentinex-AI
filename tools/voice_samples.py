"""Write short WAV samples of the same English sentences with each installed English Piper voice
(plus the Swahili voice reading English, which reproduces the 'foreign accent' bug).
Output: D:\\Sentinex\\data\\voice_samples\\<voice>__<n>.wav. Nothing is played."""
import sys, wave
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from piper import PiperVoice

SENTENCES = ["Hi Faida! It's good to hear from you. How can I help?",
             "You're welcome. I'll remind you in ten minutes.",
             "Wi-Fi is a way for devices to connect to the internet without any cables."]
OUT = BASE / "data" / "voice_samples"; OUT.mkdir(parents=True, exist_ok=True)
voices = sorted(p for p in (BASE / "models" / "tts").glob("*.onnx") if (p.with_name(p.name + ".json")).exists())
for p in voices:
    name = p.stem
    tag = name + ("__BUG-swahili-voice-reading-english" if name.startswith("sw_") else "")
    v = PiperVoice.load(str(p))
    for i, text in enumerate(SENTENCES, 1):
        chunks = list(v.synthesize(text))
        audio = np.concatenate([c.audio_int16_array for c in chunks])
        rate = chunks[0].sample_rate
        f = OUT / f"{tag}__{i}.wav"
        with wave.open(str(f), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(audio.tobytes())
        print(f"{f.name}  {rate} Hz  {len(audio)/rate:.1f}s")
