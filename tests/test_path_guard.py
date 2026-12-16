import json
from pathlib import Path

import pytest

from core.types import AccessMode, Outcome
from security.partitions import BlockedSet, detect_blocked, parse_partitions
from security.path_guard import FolderPolicy, PathGuard

ROOT = Path(__file__).resolve().parent.parent
R, W = AccessMode.READ, AccessMode.WRITE


@pytest.fixture(scope="module")
def guard():
    return PathGuard(FolderPolicy.load(ROOT / "config" / "folders.yaml"), BlockedSet(query_ok=True))


@pytest.mark.parametrize("path,mode,expected", [
    (r"D:\Projects\a.txt", R, Outcome.ALLOW),
    (r"D:\Projects\a.txt", W, Outcome.ALLOW),
    (r"D:\Sentinex\data\x.txt", W, Outcome.ALLOW),
    (r"D:\Sentinex\data\x.db", W, Outcome.DENY),
    (r"D:\Sentinex\core\bus.py", W, Outcome.CONFIRM),
    (r"C:\Users\Faida\Documents\a.docx", R, Outcome.ALLOW),
    (r"C:\Users\Faida\Documents\a.docx", W, Outcome.CONFIRM),
    (r"C:\Windows\System32\drivers\etc\hosts", R, Outcome.DENY),  # not diagnostics purpose
    (r"C:\Windows\System32", W, Outcome.DENY),
    (r"C:\ProgramData\x", R, Outcome.DENY),
    (r"C:\x.txt", W, Outcome.DENY),
    (r"C:\Users\Faida\AppData\Local\Google\Chrome\User Data\Default\Login Data", R, Outcome.DENY),
    (r"C:\Users\Faida\.ssh\id_ed25519", R, Outcome.DENY),
    (r"E:\file.txt", R, Outcome.DENY),
])
def test_basic_matrix(guard, path, mode, expected):
    assert guard.check(path, mode).outcome is expected


def test_diagnostics_read(guard):
    assert guard.check(r"C:\Windows\System32", R, purpose="diagnostics").outcome is Outcome.ALLOW


@pytest.mark.parametrize("bad", [
    r"\\?\Volume{216fb21f-4275-417d-955a-a4a3dffadca5}\Recovery",  # recovery by GUID
    r"\\?\GLOBALROOT\Device\HarddiskVolume1",
    r"\\.\PhysicalDrive0",
    r"\\server\share\x",
    r"D:\Projects\..\..\..\Windows\System32",  # traversal clamps to D:\Windows
    r"C:\Users\Faida\..\..\Windows\System32\config\SAM",
    r"C:\Users\Faida\Documents\..\..\Public\x",
    r"relative\path.txt",
    r"D:\file.txt:hidden",
    r"D:\stuff\CON",
    r"D:\stuff\nul.txt",
    "",
    "D:\\a\x00b",
])
def test_attacks_denied_or_contained(guard, bad):
    d_write = guard.check(bad, W)
    d_read = guard.check(bad, R)
    if bad.startswith("D:\\Projects\\.."):
        # normpath clamps at the drive root: stays on D:, which is allowed
        assert guard.resolve(bad).upper().startswith("D:\\")
    elif bad.startswith(r"C:\Users\Faida\Documents\..\..\Public"):
        assert d_read.outcome is Outcome.DENY  # C:\Users\Public is outside allowlist
    else:
        assert d_write.outcome is Outcome.DENY and d_read.outcome is Outcome.DENY, bad


def test_blocked_letter_denied():
    g = PathGuard(FolderPolicy.load(ROOT / "config" / "folders.yaml"),
                  BlockedSet(letters=frozenset({"D"}), query_ok=True))
    d = g.check(r"D:\x", R)
    assert d.outcome is Outcome.DENY and d.rule_id == "partition.blocked"


def test_parse_partitions():
    raw = json.dumps([
        {"DriveLetter": "\u0000", "GptType": "{c12a7328-f81f-11d2-ba4b-00a0c93ec93b}",
         "AccessPaths": ["\\\\?\\Volume{aaa}\\"]},
        {"DriveLetter": "C", "GptType": "{ebd0a0a2-b9e5-4433-87c0-68b6b72699c7}", "AccessPaths": ["C:\\"]},
        {"DriveLetter": "R", "GptType": "{de94bba4-06d1-4d40-a16a-bfd50179d6ac}", "AccessPaths": []},
    ])
    b = parse_partitions(raw)
    assert b.letters == {"R"} and b.volume_ids == {"volume{aaa}"}


def test_live_detection_on_this_pc():
    """Real machine: query works and C/D are NOT blocked."""
    b = detect_blocked()
    assert b.query_ok
    assert not ({"C", "D"} & b.letters)
    # EFI + 2x Recovery expose volume GUIDs; MSR has no volume (no access paths).
    assert len(b.volume_ids) == 3
