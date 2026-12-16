"""URL policy for the read-only browser (static checks only; DNS/IP checks happen at fetch time)."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from pathlib import Path
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit

import yaml


@dataclass(frozen=True)
class UrlVerdict:
    ok: bool
    reason: str = ""
    host: str = ""


BLOCKED_EXT = frozenset((
    ".exe .msi .msix .appx .zip .7z .rar .tar .gz .tgz .bz2 .xz .iso .img .dmg .pkg .deb .rpm .apk .jar "
    ".dll .sys .bat .cmd .ps1 .psm1 .vbs .vbe .wsf .hta .scr .cpl .lnk .reg .msp .cab .bin "
    ".pyc .whl .torrent .docm .xlsm .pptm").split())


_HOST = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


class UrlGuard:
    def __init__(self, allowed_domains: list[str]) -> None:
        self._allowed = tuple(d.lower().strip(".") for d in allowed_domains if d.strip())

    @classmethod
    def load(cls, path: str | Path) -> "UrlGuard":
        try:
            d = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        except OSError:
            d = {}  # missing config = empty allowlist = everything denied
        return cls(list(d.get("allowed_domains", [])))

    def check(self, url: str) -> UrlVerdict:
        url = url.strip()
        # Browsers treat "\\" like "/" and ignore whitespace/control characters, so "https://evil.com\\.wikipedia.org"
        # would pass a naive suffix check here but open evil.com. Refuse anything that is not plain printable ASCII.
        if not url.isascii() or not url.isprintable() or any(c in url for c in " \\\t\r\n"):
            return UrlVerdict(False, "Not a valid URL.")
        try:
            u = urlsplit(url)
            host = (u.hostname or "").lower().rstrip(".")
            port = u.port
        except ValueError:
            return UrlVerdict(False, "Not a valid URL.")
        if u.scheme != "https":
            return UrlVerdict(False, "Only https:// addresses are allowed.")
        if u.username or u.password:
            return UrlVerdict(False, "Addresses with a username or password are not allowed.")
        if port not in (None, 443):
            return UrlVerdict(False, "Only the standard https port is allowed.")
        if not _HOST.match(host):
            return UrlVerdict(False, "Not a valid host name.")
        if not host or "." not in host:
            return UrlVerdict(False, "Local or incomplete host names are not allowed.")
        try:
            ipaddress.ip_address(host)
            return UrlVerdict(False, "Raw IP addresses are not allowed.")
        except ValueError:
            pass
        if host.endswith((".local", ".internal", ".localhost", ".lan", ".home", ".corp")):
            return UrlVerdict(False, "Local network names are not allowed.")
        ext = PurePosixPath(unquote(u.path)).suffix.lower()
        if ext in BLOCKED_EXT:
            return UrlVerdict(False, "Downloads are not allowed.")
        if not any(host == d or host.endswith("." + d) for d in self._allowed):
            return UrlVerdict(False, f"{host} is not on the allowed sites list (config/web.yaml).")
        return UrlVerdict(True, host=host)
