"""Loopback-only HTTP wrapper around RemoteGateway. POST /command {"text": "..."} + Bearer token."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from remote.gateway import RemoteGateway

MAX_BODY = 2048


def make_server(gateway: RemoteGateway, port: int, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    if host not in ("127.0.0.1", "::1", "localhost"):
        raise ValueError("The remote server only binds to loopback; use your own private tunnel.")

    class H(BaseHTTPRequestHandler):
        server_version = "Sentinex"
        sys_version = ""

        def log_message(self, *a):  # no request logging to stdout
            pass

        def _send(self, status: int, reply: str) -> None:
            b = json.dumps({"reply": reply}).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)

        def do_POST(self):
            try:
                n = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                n = -1
            if self.path != "/command":
                if 0 < n <= 65536:  # drain so the client sees our answer, not a connection reset
                    self.rfile.read(n)
                self.close_connection = True
                return self._send(404, "Not found.")
            if n < 0 or n > MAX_BODY or "json" not in self.headers.get("Content-Type", ""):
                if 0 < n <= 65536:  # drain a modest body so the client sees our answer, not a reset
                    self.rfile.read(n)
                self.close_connection = True
                return self._send(400, "Bad request.")
            try:
                text = str(json.loads(self.rfile.read(n)).get("text", ""))
            except (ValueError, AttributeError):
                return self._send(400, "Bad request.")
            auth = self.headers.get("Authorization", "")
            token = auth[7:] if auth.startswith("Bearer ") else ""
            status, reply = gateway.handle(token, text)
            self._send(status, reply)

        def do_GET(self):
            self._send(405, "Use POST /command.")

    srv = ThreadingHTTPServer((host, port), H)
    srv.daemon_threads = True
    return srv


def serve_in_thread(srv: ThreadingHTTPServer) -> threading.Thread:
    t = threading.Thread(target=srv.serve_forever, daemon=True, name="remote")
    t.start()
    return t
