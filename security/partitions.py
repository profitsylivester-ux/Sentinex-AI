"""Hard-blocked partition guard (EFI, Microsoft Reserved, Recovery).

Not configurable. Two layers:
1. PathGuard only accepts drive-letter paths on allowed letters, so a partition
   with no letter (the normal state of all four) is unreachable.
2. At startup we read partition METADATA (never contents) with a fixed command
   and deny any drive letter or volume GUID whose GPT type is blocked, in case
   one was ever mounted with a letter. If the query fails, we fail closed: the
   letter allowlist still applies.
"""

from __future__ import annotations

import json
import logging
import subprocess
from dataclasses import dataclass, field

log = logging.getLogger("sentinex.partitions")

BLOCKED_GPT_TYPES: dict[str, str] = {
    "c12a7328-f81f-11d2-ba4b-00a0c93ec93b": "EFI System",
    "e3c9e316-0b5c-4db8-817d-f92df00215ae": "Microsoft Reserved",
    "de94bba4-06d1-4d40-a16a-bfd50179d6ac": "Windows Recovery",
}

# Fixed, read-only metadata query. No arguments are ever interpolated.
_QUERY = (
    "Get-Partition | Select-Object DriveLetter,GptType,AccessPaths "
    "| ConvertTo-Json -Compress"
)


@dataclass(frozen=True)
class BlockedSet:
    letters: frozenset[str] = field(default_factory=frozenset)  # upper-case, e.g. {"E"}
    volume_ids: frozenset[str] = field(default_factory=frozenset)  # lower-case "volume{...}"
    query_ok: bool = False


def parse_partitions(raw_json: str) -> BlockedSet:
    data = json.loads(raw_json) if raw_json.strip() else []
    if isinstance(data, dict):
        data = [data]
    letters, vols = set(), set()
    for p in data:
        gpt = str(p.get("GptType") or "").strip("{}").lower()
        if gpt not in BLOCKED_GPT_TYPES:
            continue
        letter = p.get("DriveLetter")
        # PowerShell serialises a missing letter as "\u0000" or null.
        if isinstance(letter, str) and letter.strip("\x00").isalpha():
            letters.add(letter.strip("\x00").upper())
        for ap in p.get("AccessPaths") or []:
            ap = str(ap).lower()
            if "volume{" in ap:
                vols.add(ap[ap.index("volume{"):].rstrip("\\"))
    return BlockedSet(frozenset(letters), frozenset(vols), True)


def detect_blocked() -> BlockedSet:
    try:
        out = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _QUERY],
            capture_output=True, text=True, timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if out.returncode != 0:
            raise RuntimeError(out.stderr.strip()[:300])
        return parse_partitions(out.stdout)
    except Exception as exc:  # fail closed
        log.warning("Partition query failed (%s); relying on drive-letter allowlist", exc)
        return BlockedSet()
