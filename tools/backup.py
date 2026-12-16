"""Backup / restore of Sentinex user data. Never deletes anything.

  python tools/backup.py create            -> data/snapshots/sentinex-backup-<time>.zip
  python tools/backup.py list
  python tools/backup.py verify FILE
  python tools/backup.py restore FILE      (dry run: shows what would change)
  python tools/backup.py restore FILE --apply   (existing files are renamed *.before-restore-<time>, never removed)

Included: memory, reminders, settings, tasks, calendar, config/*.yaml, audit log.
Never included: remote.json (token hash), models, logs other than the audit log, debug audio, pip caches.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

DATA_FILES = ["data/memory.db", "data/reminders.db", "data/tokens.db", "data/settings.json",
              "data/tasks.md", "data/calendar.ics", "data/logs/audit.jsonl"]
CONFIG_DIR = "config"
NEVER = {"data/remote.json"}
SNAP = "data/snapshots"
MANIFEST = "manifest.json"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _read(base: Path, rel: str) -> bytes | None:
    p = base / rel
    if not p.is_file():
        return None
    if rel.endswith(".db"):  # consistent copy even while the app is running
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "c.db"
            src = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
            dst = sqlite3.connect(tmp)
            try:
                src.backup(dst)
            finally:
                dst.close(); src.close()
            return tmp.read_bytes()
    return p.read_bytes()


def wanted(base: Path) -> list[str]:
    rels = [r for r in DATA_FILES]
    cfg = base / CONFIG_DIR
    if cfg.is_dir():
        rels += [f"{CONFIG_DIR}/{p.name}" for p in sorted(cfg.glob("*.yaml"))]
    return [r for r in rels if r not in NEVER]


def allowed_name(name: str) -> bool:
    """Only names this tool itself writes may be restored (blocks ../ and absolute paths)."""
    if "\\" in name or name.startswith("/") or ":" in name:
        return False
    parts = PurePosixPath(name).parts
    if ".." in parts or name in NEVER:
        return False
    return name in DATA_FILES or (len(parts) == 2 and parts[0] == CONFIG_DIR and name.endswith(".yaml"))


def create(base: Path, now: datetime | None = None) -> Path:
    now = now or datetime.now()
    out_dir = base / SNAP
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"sentinex-backup-{now:%Y%m%d-%H%M%S}.zip"
    n = 1
    while out.exists():  # never overwrite
        out = out_dir / f"sentinex-backup-{now:%Y%m%d-%H%M%S}-{n}.zip"; n += 1
    manifest, blobs = {}, {}
    for rel in wanted(base):
        data = _read(base, rel)
        if data is not None:
            blobs[rel] = data
            manifest[rel] = {"sha256": _sha(data), "size": len(data)}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel, data in blobs.items():
            z.writestr(rel, data)
        z.writestr(MANIFEST, json.dumps({"created": now.isoformat(timespec="seconds"), "files": manifest}, indent=1))
    return out


def verify(zpath: Path) -> list[str]:
    """Return a list of problems (empty = backup is intact)."""
    problems: list[str] = []
    try:
        with zipfile.ZipFile(zpath) as z:
            if MANIFEST not in z.namelist():
                return ["no manifest"]
            files = json.loads(z.read(MANIFEST))["files"]
            for name, meta in files.items():
                if not allowed_name(name):
                    problems.append(f"not allowed: {name}")
                elif name not in z.namelist():
                    problems.append(f"missing: {name}")
                elif _sha(z.read(name)) != meta["sha256"]:
                    problems.append(f"hash mismatch: {name}")
            for name in z.namelist():
                if name != MANIFEST and name not in files:
                    problems.append(f"unlisted file: {name}")
    except (zipfile.BadZipFile, OSError, KeyError, ValueError) as e:
        problems.append(f"unreadable: {e}")
    return problems


def restore(zpath: Path, base: Path, apply: bool = False, now: datetime | None = None) -> list[str]:
    """Dry run unless apply=True. Existing files are renamed, never deleted."""
    problems = verify(zpath)
    if problems:
        raise ValueError("backup not intact: " + "; ".join(problems))
    now = now or datetime.now()
    stamp = f"{now:%Y%m%d-%H%M%S}"
    actions: list[str] = []
    with zipfile.ZipFile(zpath) as z:
        for name in json.loads(z.read(MANIFEST))["files"]:
            target = base / name
            if target.exists():
                keep = target.with_name(f"{target.name}.before-restore-{stamp}")
                actions.append(f"keep old as {keep.name}; restore {name}")
                if apply:
                    target.rename(keep)
            else:
                actions.append(f"restore {name}")
            if apply:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(name))
    return actions


def main(argv: list[str]) -> int:
    base = Path(__file__).resolve().parent.parent
    cmd = argv[0] if argv else "help"
    if cmd == "create":
        out = create(base); print(f"Backup written: {out} ({out.stat().st_size} bytes)"); return 0
    if cmd == "list":
        for p in sorted((base / SNAP).glob("sentinex-backup-*.zip")):
            print(p.name, p.stat().st_size)
        return 0
    if cmd in ("verify", "restore") and len(argv) >= 2:
        z = Path(argv[1])
        if not z.is_absolute() and not z.exists():
            z = base / SNAP / argv[1]
        if cmd == "verify":
            probs = verify(z); print("OK: backup is intact" if not probs else "PROBLEMS: " + "; ".join(probs))
            return 0 if not probs else 1
        try:
            acts = restore(z, base, apply="--apply" in argv)
        except ValueError as e:
            print(e); return 1
        print("\n".join(acts))
        print("Restored." if "--apply" in argv else "Dry run only. Add --apply to restore (close Sentinex first).")
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
