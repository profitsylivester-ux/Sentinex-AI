import os
import subprocess
from pathlib import Path

import pytest

from core.types import Outcome
from monitoring.storage_scan import scan_root
from security.estop import SystemControl
from security.partitions import BlockedSet
from security.path_guard import FolderPolicy, PathGuard

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def guard():
    return PathGuard(FolderPolicy.load(ROOT / "config" / "folders.yaml"), BlockedSet(query_ok=True))


@pytest.fixture()
def tree(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "big.bin").write_bytes(b"x" * 300_000)
    (tmp_path / "b" / "cache").mkdir(parents=True)
    (tmp_path / "b" / "cache" / "c.tmp").write_bytes(b"x" * 100_000)
    (tmp_path / "note.txt").write_text("hi")
    # A junction to a folder OUTSIDE the scanned tree must be skipped, never followed.
    # The target is a harmless temp folder (never a system folder).
    outside = tmp_path.parent / (tmp_path.name + "_outside")
    outside.mkdir(exist_ok=True)
    (outside / "must_not_count.bin").write_bytes(b"x" * 10)
    junction = tmp_path / "jx"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(outside)],
                   capture_output=True, check=True)
    yield tmp_path
    os.rmdir(junction)  # removes the link only


def _listing(root: Path) -> list[str]:
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not os.path.islink(os.path.join(dirpath, d))
                       and not (os.stat(os.path.join(dirpath, d), follow_symlinks=False).st_file_attributes & 0x400)]
        out += [os.path.join(dirpath, f) for f in filenames]
    return sorted(out)


def test_scan_reads_only_and_skips_junctions(guard, tree):
    before = _listing(tree)
    r = scan_root(str(tree), guard)
    assert r.files == 3 and r.skipped_links == 1
    assert r.largest_files[0].path.endswith("big.bin")
    assert r.cache_like_gb >= 0 and not r.cancelled
    assert _listing(tree) == before  # nothing changed


def test_scan_refuses_denied_root(guard):
    with pytest.raises(PermissionError):
        scan_root(r"C:\Windows", guard)
    with pytest.raises(PermissionError):
        scan_root(r"\\?\Volume{216fb21f-4275-417d-955a-a4a3dffadca5}" + "\\", guard)


def test_scan_cancel(guard, tree):
    ctl = SystemControl(); ctl.emergency_stop()
    assert scan_root(str(tree), guard, ctl).cancelled


def test_load_latest_report_round_trip(guard, tree, tmp_path):
    from monitoring.storage_scan import load_latest_report, save_report

    out = tmp_path / "exports"
    assert load_latest_report(out) is None  # empty folder
    r = scan_root(str(tree), guard)
    save_report([r], out)
    reports, path = load_latest_report(out)
    assert reports[0].files == r.files and reports[0].total_gb == r.total_gb
    assert path.name.startswith("storage_baseline_")


def test_load_latest_report_survives_corrupt_file(tmp_path):
    from monitoring.storage_scan import load_latest_report

    out = tmp_path / "exports"
    out.mkdir()
    (out / "storage_baseline_20990101_000000.json").write_text("{not json", encoding="utf-8")
    assert load_latest_report(out) is None
