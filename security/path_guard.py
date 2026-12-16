"""PathGuard: deterministic allow/confirm/deny for every file path Sentinex touches.

Order of checks (first match wins, fail closed):
  hard rules (device/UNC/ADS/reserved names, blocked partitions, letter allowlist)
  -> deny_paths -> diagnostics -> write rules / read rules -> default DENY
"""

from __future__ import annotations

import ntpath
import os
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from core.types import AccessMode, Decision, Outcome, Tier
from security.partitions import BlockedSet, detect_blocked

ALLOWED_LETTERS = frozenset({"C", "D"})
_RESERVED = re.compile(r"^(con|prn|aux|nul|com[0-9]|lpt[0-9])(\..*)?$", re.I)


def _deny(rule: str, why: str) -> Decision:
    return Decision(outcome=Outcome.DENY, tier=Tier.PRIVILEGED, rule_id=rule, explanation=why)


def _norm(p: str) -> str:
    return ntpath.normcase(ntpath.normpath(p)).rstrip("\\") + "\\"


def _under(path_n: str, root: str) -> bool:
    return path_n.startswith(_norm(root))


@dataclass(frozen=True)
class FolderPolicy:
    user_home: str
    read_roots: tuple[str, ...]
    write_roots: tuple[str, ...]
    diagnostic_roots: tuple[str, ...]
    deny_paths: tuple[str, ...]
    self_root: str
    self_writable: str

    @classmethod
    def load(cls, path: str | Path) -> "FolderPolicy":
        d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        return cls(
            user_home=d["user_home"],
            read_roots=tuple(d.get("read_roots", [])),
            write_roots=tuple(d.get("write_roots", [])),
            diagnostic_roots=tuple(d.get("diagnostic_roots", [])),
            deny_paths=tuple(d.get("deny_paths", [])),
            self_root=d["self_root"],
            self_writable=d["self_writable"],
        )


# Phase 8: secret-looking file names are denied on any allowed drive, read or write.
_SECRET_NAME = re.compile(
    r"^(?:\.env(?:\..*)?|id_(?:rsa|dsa|ecdsa|ed25519)(?:\.pub)?|.*\.(?:pem|key|pfx|p12|kdbx|ppk|keystore|jks)|"
    r"credentials?(?:\..*)?|.*_credentials?\.json|token.*\.json|secrets?\.(?:json|ya?ml|txt|toml)|remote\.json|"
    r"\.netrc|\.npmrc|\.pypirc|\.git-credentials|login data|cookies|web data)$", re.I)
# Sentinex's own state under data\: never written by a tool (audit trail, databases, settings, pairing token).
_STATE_NAME = re.compile(r"^(?:audit\.jsonl|settings\.json|.*\.(?:db|db-wal|db-shm|db-journal|sqlite))$", re.I)


class PathGuard:
    def __init__(self, policy: FolderPolicy, blocked: BlockedSet | None = None) -> None:
        self.policy = policy
        self.blocked = blocked if blocked is not None else detect_blocked()

    def resolve(self, raw: str) -> str | None:
        """Absolute, symlink/junction-resolved path, or None if inherently unsafe."""
        if not raw or "\x00" in raw:
            return None
        s = raw.strip().replace("/", "\\")
        if s.startswith("\\\\"):  # UNC, \\?\, \\.\ device and volume paths
            return None
        if not re.match(r"^[A-Za-z]:\\", s):  # must be absolute with drive letter
            return None
        if ":" in s[2:]:  # alternate data streams
            return None
        for part in s[3:].split("\\"):
            if part and _RESERVED.match(part.rstrip(" .")):
                return None
        try:
            real = os.path.realpath(s)  # resolves .., symlinks and junctions
        except (OSError, ValueError):
            return None
        if real.startswith("\\\\?\\") and re.match(r"^\\\\\?\\[A-Za-z]:\\", real):
            real = real[4:]
        if real.startswith("\\\\"):  # junction pointing at a volume GUID / network
            return None
        return real

    def check(self, raw: str, mode: AccessMode, purpose: str = "general") -> Decision:
        real = self.resolve(raw)
        if real is None:
            return _deny("path.invalid", "Path is not a plain local drive path or is unsafe.")
        letter = real[0].upper()
        if letter in self.blocked.letters:
            return _deny("partition.blocked", "Path is on a hard-blocked system/recovery partition.")
        if letter not in ALLOWED_LETTERS:
            return _deny("drive.not_allowed", f"Drive {letter}: is not in the allowed drives.")

        p = _norm(real)
        pol = self.policy
        for d in pol.deny_paths:
            if _under(p, d):
                return _deny("path.secret_store", "Path is a protected secret store.")

        name = ntpath.basename(real).rstrip(" .")
        if _SECRET_NAME.match(name):
            return _deny("path.secret_name", "File name looks like a secret or key file.")
        if mode is AccessMode.WRITE and _STATE_NAME.match(name) and _under(p, _norm(pol.self_root)):
            return _deny("path.sentinex_state", "Sentinex's own audit log, databases and settings are never written by tools.")

        if any(_under(p, r) for r in pol.diagnostic_roots):
            if mode is AccessMode.READ and purpose == "diagnostics":
                return Decision(outcome=Outcome.ALLOW, tier=Tier.READ_ONLY,
                                rule_id="read.diagnostics", explanation="System folder, diagnostics read.")
            return _deny("path.system", "System folders are diagnostics-only and never written.")

        if mode is AccessMode.READ:
            if any(_under(p, r) for r in pol.read_roots):
                return Decision(outcome=Outcome.ALLOW, tier=Tier.READ_ONLY,
                                rule_id="read.allowed", explanation="Path is in a read root.")
            return _deny("read.not_allowed", "Path is outside the read allowlist.")

        # WRITE
        if _under(p, pol.self_root) and not _under(p, pol.self_writable):
            return Decision(outcome=Outcome.CONFIRM, tier=Tier.CONFIRM,
                            rule_id="write.self", explanation="Write inside Sentinex's own files.")
        if any(_under(p, r) for r in pol.write_roots):
            return Decision(outcome=Outcome.ALLOW, tier=Tier.LOW_RISK,
                            rule_id="write.allowed", explanation="Path is in a free write root.")
        if _under(p, pol.user_home):
            return Decision(outcome=Outcome.CONFIRM, tier=Tier.CONFIRM,
                            rule_id="write.user_home", explanation="Write under the user profile on C:.")
        return _deny("write.not_allowed", "Path is outside the write allowlist.")
