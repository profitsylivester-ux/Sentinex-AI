"""Ollama client. Talks to the local server only (loopback hosts are enforced)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from urllib.parse import urlparse

from ai.provider import Completion, Message, Provider, ProviderError

_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class OllamaProvider(Provider):
    name, local = "ollama", True

    def __init__(self, model: str, base_url: str = "http://127.0.0.1:11434", timeout: float = 120) -> None:
        host = urlparse(base_url).hostname
        if host not in _LOOPBACK:
            raise ValueError(f"Ollama must be on this PC (got host {host!r})")
        self.model, self._base, self._timeout = model, base_url.rstrip("/"), timeout

    def _call(self, path: str, body: dict | None, timeout: float) -> dict:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self._base + path, data=data,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())

    def available(self) -> bool:
        try:
            tags = self._call("/api/tags", None, 2)
        except (OSError, ValueError):
            return False
        names = {m.get("name", "") for m in tags.get("models", [])}
        return self.model in names or any(n.split(":")[0] == self.model for n in names)

    def complete(self, messages, *, max_tokens=400, temperature=0.4) -> Completion:
        body = {"model": self.model, "stream": False,
                "messages": [{"role": m.role, "content": m.content} for m in messages],
                "options": {"num_predict": max_tokens, "temperature": temperature}}
        try:
            out = self._call("/api/chat", body, self._timeout)
        except (OSError, ValueError) as e:
            raise ProviderError(f"Ollama call failed: {e}") from e
        return Completion(out.get("message", {}).get("content", "").strip(),
                          out.get("prompt_eval_count", 0), out.get("eval_count", 0),
                          self.name, self.model)
