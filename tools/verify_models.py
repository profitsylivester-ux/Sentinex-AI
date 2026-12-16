"""Check model files against recorded SHA-256 values (models/voice_hashes.json) and Ollama blob digests.

  python tools/verify_models.py            -> local voice/STT/VAD files
  python tools/verify_models.py --ollama   -> also hashes the chat model's blobs (can take a minute)
Exit code 0 only if everything checked matches. Reads only; changes nothing.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_local(models: Path) -> list[tuple[str, str]]:
    rec = json.loads((models / "voice_hashes.json").read_text(encoding="utf-8"))
    out = []
    for name, meta in rec.items():
        found = [p for p in ([models / name] if "/" in name else models.rglob(name)) if p.is_file()]
        if not found:
            out.append((name, "MISSING")); continue
        out.append((name, "OK" if sha256_file(found[0]) == meta["sha256"] else "MISMATCH"))
    return out


def check_ollama(ollama_dir: Path, model: str) -> list[tuple[str, str]]:
    name, _, tag = model.partition(":")
    man = ollama_dir / "manifests" / "registry.ollama.ai" / "library" / name / (tag or "latest")
    if not man.is_file():
        return [(model, f"MISSING manifest in {ollama_dir}")]
    m = json.loads(man.read_text(encoding="utf-8"))
    digests = [m["config"]["digest"]] + [layer["digest"] for layer in m["layers"]]
    out = []
    for d in digests:
        blob = ollama_dir / "blobs" / d.replace(":", "-")
        out.append((d[:19], "MISSING" if not blob.is_file() else "OK" if sha256_file(blob) == d.split(":")[1] else "MISMATCH"))
    return out


def main(argv: list[str]) -> int:
    base = Path(__file__).resolve().parent.parent
    results = check_local(base / "models")
    if "--ollama" in argv:
        import os
        d = Path(os.environ.get("OLLAMA_MODELS") or (Path.home() / ".ollama" / "models"))
        try:
            model = json.loads((base / "data" / "settings.json").read_text(encoding="utf-8")).get("chat_model", "llama3.2:3b")
        except (OSError, ValueError):
            model = "llama3.2:3b"
        print(f"Ollama models folder: {d}")
        results += check_ollama(d, model)
    for n, r in results:
        print(f"{r:9} {n}")
    bad = [n for n, r in results if r != "OK"]
    print("ALL OK" if not bad else f"{len(bad)} problem(s)")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
