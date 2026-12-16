"""Storage Intelligence baseline: READ-ONLY scan.

- Every directory is checked by PathGuard before it is listed.
- Junctions/symlinks are never followed (avoids loops and escapes).
- Cancellable via SystemControl.checkpoint().
- Produces a report only; it never deletes, moves or modifies anything.
"""

from __future__ import annotations

import heapq
import json
import os
import time
from collections import defaultdict
from pathlib import Path

from pydantic import BaseModel

from core.types import AccessMode, Outcome
from security.estop import SystemControl
from security.path_guard import PathGuard

# Categories are hints for later recommendations. Nothing is auto-deleted.
PROTECTED_HINTS = (".git", ".venv", "node_modules", "site-packages")
CACHE_HINTS = ("\\temp\\", "\\cache\\", "\\inetcache\\", "\\crashdumps\\", "\\pip-cache\\", "\\npm-cache\\")


class FileEntry(BaseModel):
    path: str
    size_mb: float


class RootReport(BaseModel):
    root: str
    total_gb: float
    files: int
    dirs: int
    denied_dirs: int
    skipped_links: int
    errors: int
    top_children_gb: dict[str, float]
    largest_files: list[FileEntry]
    by_extension_gb: dict[str, float]
    cache_like_gb: float
    seconds: float
    cancelled: bool = False


def scan_root(root: str, guard: PathGuard, control: SystemControl | None = None,
              top_n: int = 25, max_seconds: float = 600) -> RootReport:
    t0 = time.perf_counter()
    d = guard.check(root, AccessMode.READ)
    if d.outcome is not Outcome.ALLOW:
        raise PermissionError(f"{root}: {d.rule_id}")

    root = guard.resolve(root)  # type: ignore[assignment]
    total = files = dirs = denied = links = errors = 0
    cache_bytes = 0
    children: dict[str, int] = defaultdict(int)
    exts: dict[str, int] = defaultdict(int)
    largest: list[tuple[int, str]] = []
    cancelled = False
    stack = [root]

    while stack:
        if control:
            try:
                control.checkpoint()
            except Exception:
                cancelled = True
                break
        if time.perf_counter() - t0 > max_seconds:
            cancelled = True
            break
        cur = stack.pop()
        if guard.check(cur, AccessMode.READ).outcome is not Outcome.ALLOW:
            denied += 1
            continue
        dirs += 1
        rel = os.path.relpath(cur, root)
        child = rel.split(os.sep)[0] if rel != "." else "(root files)"
        try:
            with os.scandir(cur) as it:
                for e in it:
                    try:
                        if e.is_symlink() or (e.is_dir(follow_symlinks=False) and _is_junction(e)):
                            links += 1
                            continue
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                            continue
                        size = e.stat(follow_symlinks=False).st_size
                    except OSError:
                        errors += 1
                        continue
                    files += 1
                    total += size
                    top_key = child if rel != "." else "(root files)"
                    children[top_key] += size
                    exts[os.path.splitext(e.name)[1].lower() or "(none)"] += size
                    if any(h in e.path.lower() for h in CACHE_HINTS):
                        cache_bytes += size
                    if len(largest) < top_n:
                        heapq.heappush(largest, (size, e.path))
                    elif size > largest[0][0]:
                        heapq.heapreplace(largest, (size, e.path))
        except OSError:
            errors += 1

    gb = lambda n: round(n / 1024**3, 2)  # noqa: E731
    return RootReport(
        root=root, total_gb=gb(total), files=files, dirs=dirs, denied_dirs=denied,
        skipped_links=links, errors=errors,
        top_children_gb=dict(sorted(((k, gb(v)) for k, v in children.items()), key=lambda kv: -kv[1])[:20]),
        largest_files=[FileEntry(path=p, size_mb=round(s / 1024**2, 1)) for s, p in sorted(largest, reverse=True)],
        by_extension_gb=dict(sorted(((k, gb(v)) for k, v in exts.items()), key=lambda kv: -kv[1])[:15]),
        cache_like_gb=gb(cache_bytes),
        seconds=round(time.perf_counter() - t0, 1),
        cancelled=cancelled,
    )


def _is_junction(entry: os.DirEntry) -> bool:
    try:
        return bool(entry.stat(follow_symlinks=False).st_file_attributes & 0x400)  # REPARSE_POINT
    except (OSError, AttributeError):
        return False


def save_report(reports: list[RootReport], out_dir: str | Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"storage_baseline_{time.strftime('%Y%m%d_%H%M%S')}.json"
    p.write_text("[" + ",".join(r.model_dump_json(indent=2) for r in reports) + "]", encoding="utf-8")
    return p


def load_latest_report(out_dir: str | Path) -> tuple[list[RootReport], Path] | None:
    """Read the newest saved baseline. Returns None if there is none or it cannot be parsed.
    Read-only: the file is never modified."""
    files = sorted(Path(out_dir).glob("storage_baseline_*.json"))  # names sort by timestamp
    if not files:
        return None
    p = files[-1]
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return [RootReport.model_validate(r) for r in data], p
    except (OSError, ValueError):  # json and pydantic validation errors are both ValueError
        return None


if __name__ == "__main__":  # manual run: python -m monitoring.storage_scan
    import sys

    from security.path_guard import FolderPolicy

    base = Path(__file__).resolve().parent.parent
    g = PathGuard(FolderPolicy.load(base / "config" / "folders.yaml"))
    roots = sys.argv[1:] or ["D:\\", g.policy.user_home]
    reps = [scan_root(r, g) for r in roots]
    for r in reps:
        print(f"{r.root}: {r.total_gb} GB, {r.files} files, {r.dirs} dirs, denied={r.denied_dirs}, "
              f"links skipped={r.skipped_links}, errors={r.errors}, cache-like={r.cache_like_gb} GB, {r.seconds}s")
        for k, v in list(r.top_children_gb.items())[:8]:
            print(f"    {v:>8} GB  {k}")
    print("Report:", save_report(reps, base / "data" / "exports"))
