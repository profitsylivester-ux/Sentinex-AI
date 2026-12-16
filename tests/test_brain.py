import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ai.ollama import OllamaProvider
from ai.provider import FakeProvider, Message, ProviderError
from ai.router import Router, TaskProfile
from ai.tokens import TokenTracker
from core.bus import EventBus, Topics
from core.orchestrator import Orchestrator
from core.types import Origin, UserRequest
from security.estop import SystemControl


def test_router_prefers_first_available_and_skips_down():
    a, b = FakeProvider(is_up=False, name="a"), FakeProvider(name="b")
    assert Router([a, b]).choose(TaskProfile()) is b


def test_router_private_never_uses_remote():
    remote = FakeProvider(name="cloud", local=False)
    with pytest.raises(ProviderError):
        Router([remote]).choose(TaskProfile(private=True))
    assert Router([remote]).choose(TaskProfile(private=False)) is remote


def test_token_tracker_totals_and_summary(tmp_path):
    from ai.provider import Completion
    t = TokenTracker(tmp_path / "t.db")
    t.record(Completion("x", 10, 5, "ollama", "m")); t.record(Completion("y", 1, 2, "ollama", "m"))
    assert t.totals() == {"ollama/m": (2, 11, 7)}
    assert "| ollama/m | 2 | 11 | 7 |" in t.summary_markdown()
    t.close()


def test_ollama_refuses_non_loopback_host():
    with pytest.raises(ValueError):
        OllamaProvider("m", "http://example.com:11434")


@pytest.fixture
def server():
    seen = {}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _send(self, obj):
            b = json.dumps(obj).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers()
            self.wfile.write(b)
        def do_GET(self):
            self._send({"models": [{"name": "tiny:latest"}]})
        def do_POST(self):
            seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self._send({"message": {"content": " hi there "}, "prompt_eval_count": 7, "eval_count": 3})

    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}", seen
    s.shutdown()


def test_ollama_client_against_fake_server(server):
    url, seen = server
    p = OllamaProvider("tiny", url)
    assert p.available() is True
    c = p.complete([Message("user", "yo")], max_tokens=50)
    assert (c.text, c.tokens_in, c.tokens_out, c.model) == ("hi there", 7, 3, "tiny")
    assert seen["body"]["stream"] is False and seen["body"]["options"]["num_predict"] == 50
    assert OllamaProvider("other", url).available() is False


def test_ollama_down_is_unavailable_and_errors():
    p = OllamaProvider("m", "http://127.0.0.1:1", timeout=1)
    assert p.available() is False
    with pytest.raises(ProviderError):
        p.complete([Message("user", "x")])


class Rig:
    def __init__(self, provider=None, tracker=None):
        self.bus = EventBus(); self.control = SystemControl(self.bus)
        self.provider = provider or FakeProvider(reply="hello")
        self.orc = Orchestrator(self.bus, self.control, Router([self.provider]), tracker)
        self.replies = []
        self.bus.subscribe(Topics.REPLY_READY, lambda e: self.replies.append(e.payload))

    def ask(self, text, origin=Origin.LOCAL_UI, lang="en"):
        from core.types import Event
        self.bus.publish(Event(topic=Topics.REQUEST_RECEIVED,
                               payload=UserRequest(text=text, origin=origin, language=lang)))


def test_request_gets_reply_with_origin_and_language():
    r = Rig(); r.ask("hi", Origin.VOICE, "sw")
    assert r.replies[0]["text"] == "hello" and r.replies[0]["origin"] == "voice"
    assert r.replies[0]["language"] == "sw" and "sw" in r.provider.calls[0][0].content


def test_history_is_sent_on_next_turn():
    r = Rig(); r.ask("one"); r.ask("two")
    assert [m.content for m in r.provider.calls[1]][1:] == ["one", "hello", "two"]


def test_provider_failure_gives_honest_reply():
    r = Rig(FakeProvider(fail=True)); r.ask("hi")
    assert r.replies[0]["ok"] is False and "can't reach" in r.replies[0]["text"]


def test_estop_before_request_gives_no_reply():
    r = Rig(); r.control.emergency_stop(); r.ask("hi")
    assert r.replies == [] and r.provider.calls == []


def test_estop_during_generation_discards_reply():
    r = Rig()
    inner = r.provider.complete
    def slow(msgs, **kw):
        c = inner(msgs, **kw); r.control.emergency_stop(); return c
    r.provider.complete = slow
    r.ask("hi")
    assert r.replies == []


def test_tokens_recorded(tmp_path):
    t = TokenTracker(tmp_path / "t.db"); r = Rig(tracker=t); r.ask("hi")
    assert t.totals()["fake/fake-1"][0] == 1
    t.close()


def test_real_ollama_model_answers():
    p = OllamaProvider("llama3.2:3b")
    if not p.available():
        pytest.skip("Ollama or llama3.2:3b not available")
    import time
    t0 = time.time()
    c = p.complete([Message("user", "Reply with the single word: pong")], max_tokens=20, temperature=0)
    dt = time.time() - t0
    assert "pong" in c.text.lower() and c.tokens_out > 0
    print(f"real model: {c.tokens_out} tokens in {dt:.1f}s")
