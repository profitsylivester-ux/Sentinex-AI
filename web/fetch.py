"""Fetchers. RealFetcher resolves DNS itself, refuses non-public IPs, connects to the
pinned IP (TLS name = original host), and re-validates every redirect hop."""

from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
from abc import ABC, abstractmethod
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

from web.guard import UrlGuard

MAX_BYTES = 1_500_000
MAX_HOPS = 3
TIMEOUT = 10.0
UA = "Sentinex/1.0 (read-only local assistant)"


class FetchError(RuntimeError):
    pass


@dataclass(frozen=True)
class FetchResult:
    url: str
    status: int
    content_type: str
    body: bytes


class Fetcher(ABC):
    @abstractmethod
    def fetch(self, url: str) -> FetchResult: ...


class FakeFetcher(Fetcher):
    def __init__(self, pages: dict[str, FetchResult | str] | None = None) -> None:
        self.pages, self.calls = pages or {}, []

    def fetch(self, url):
        self.calls.append(url)
        p = self.pages.get(url)
        if p is None:
            raise FetchError("page not found (fake)")
        return p if isinstance(p, FetchResult) else FetchResult(url, 200, "text/html", p.encode())


def public_ip(ip: str) -> bool:
    a = ipaddress.ip_address(ip)
    if isinstance(a, ipaddress.IPv6Address) and a.ipv4_mapped:
        a = a.ipv4_mapped
    return a.is_global and not a.is_multicast


class _Pinned(http.client.HTTPSConnection):
    def __init__(self, host: str, ip: str, timeout: float) -> None:
        super().__init__(host, 443, timeout=timeout, context=ssl.create_default_context())
        self._ip = ip

    def connect(self):
        sock = socket.create_connection((self._ip, 443), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


def _default_resolver(host: str) -> list[str]:
    return sorted({i[4][0] for i in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)})


def _default_transport(host: str, ip: str, path: str):
    c = _Pinned(host, ip, TIMEOUT)
    try:
        c.request("GET", path, headers={"User-Agent": UA, "Accept": "text/html,text/plain;q=0.9",
                                         "Accept-Encoding": "identity", "Connection": "close"})
        r = c.getresponse()
        body = r.read(MAX_BYTES + 1)
        return r.status, {k.lower(): v for k, v in r.getheaders()}, body
    finally:
        c.close()


class RealFetcher(Fetcher):
    def __init__(self, guard: UrlGuard, resolver=_default_resolver, transport=_default_transport) -> None:
        self._guard, self._resolve, self._transport = guard, resolver, transport

    def fetch(self, url: str) -> FetchResult:
        for _ in range(MAX_HOPS + 1):
            v = self._guard.check(url)
            if not v.ok:
                raise FetchError(v.reason)
            try:
                ips = self._resolve(v.host)
            except OSError as e:
                raise FetchError(f"Could not look up {v.host}.") from e
            if not ips or not all(public_ip(i) for i in ips):
                raise FetchError(f"{v.host} points at a non-public address; blocked.")
            u = urlsplit(url)
            path = (u.path or "/") + (f"?{u.query}" if u.query else "")
            try:
                status, headers, body = self._transport(v.host, ips[0], path)
            except (OSError, http.client.HTTPException, ssl.SSLError) as e:
                raise FetchError(f"Connection failed: {type(e).__name__}") from e
            if status in (301, 302, 303, 307, 308):
                loc = headers.get("location")
                if not loc:
                    raise FetchError("Redirect without a target.")
                url = urljoin(url, loc)
                continue
            if len(body) > MAX_BYTES:
                raise FetchError("Page is larger than 1.5 MB; not fetched.")
            ctype = headers.get("content-type", "").split(";")[0].strip().lower()
            if ctype not in ("text/html", "text/plain"):
                raise FetchError(f"Not a text page ({ctype or 'unknown type'}).")
            if status >= 400:
                raise FetchError(f"The site answered with error {status}.")
            return FetchResult(url, status, ctype, body)
        raise FetchError("Too many redirects.")
