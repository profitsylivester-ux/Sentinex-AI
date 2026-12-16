"""Download voice models into D:\\Sentinex\\models with resume and hash checks.
LFS files are checked against the SHA-256 published by Hugging Face; small
non-LFS files are size-checked; Silero is checked against its git blob SHA-1.
All computed SHA-256 values are written to models/voice_hashes.json."""
import hashlib, json, subprocess, sys
from pathlib import Path

M = Path(r"D:\Sentinex\models")
HF = "https://huggingface.co"
W = "Systran/faster-whisper-small"
P = "rhasspy/piper-voices"
S = "https://raw.githubusercontent.com/snakers4/silero-vad/master/src/silero_vad/data/silero_vad.onnx"
# (url, dest, size, sha256|None, git_blob_sha1|None)
F = [(f"{HF}/{W}/resolve/main/{n}", M/"stt/faster-whisper-small"/n, sz, h, None) for n, sz, h in [
    ("config.json", 2370, None), ("tokenizer.json", 2203239, None),
    ("vocabulary.txt", 459861, None),
    ("model.bin", 483546902, "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671")]]
for d, n, sz, h in [
    ("en/en_US/lessac/medium", "en_US-lessac-medium.onnx", 63201294, "5efe09e69902187827af646e1a6e9d269dee769f9877d17b16b1b46eeaaf019f"),
    ("en/en_US/lessac/medium", "en_US-lessac-medium.onnx.json", 4885, None),
    ("sw/sw_CD/lanfrica/medium", "sw_CD-lanfrica-medium.onnx", 63221984, "24c66f055c046d9c6ca550178aecfec016259a5b9c64d4c56724efeeea4b2ed5"),
    ("sw/sw_CD/lanfrica/medium", "sw_CD-lanfrica-medium.onnx.json", 6135, None)]:
    F.append((f"{HF}/{P}/resolve/main/{d}/{n}", M/"tts"/n, sz, h, None))
F.append((S, M/"vad/silero_vad.onnx", 2204103, None, "f3aa68d990e039c19832edc9c04f79e473bf71b3"))

out, bad = {}, 0
for url, dest, size, sha, blob in F:
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["curl", "-sSL", "--fail", "-C", "-", "--retry", "5", "-o", str(dest), url], check=False)
    data = dest.read_bytes() if dest.exists() else b""
    h = hashlib.sha256(data).hexdigest()
    ok = len(data) == size
    if sha: ok = ok and h == sha
    if blob: ok = ok and hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == blob
    out[dest.name] = {"sha256": h, "size": len(data), "ok": ok}
    bad += not ok
    print(("OK  " if ok else "FAIL"), dest.name, len(data), flush=True)
(M/"voice_hashes.json").write_text(json.dumps(out, indent=2))
sys.exit(1 if bad else 0)
