import pytest

from ai.provider import FakeProvider
from ai.router import Router
from core.bus import EventBus, Topics
from core.chat_guard import REFUSAL, WEB_REFUSAL, reply_makes_unbacked_claims, unmatched_request_refusal
from core.orchestrator import Orchestrator
from core.types import Event, Origin, UserRequest
from security.estop import SystemControl
from tests.test_actions import rig  # noqa: F401

MUST_REFUSE = [
    "add task buy bread", "add a task: call Ann", "what do I need to do today, show my tasks please",
    "do I have any meetings tomorrow", "when is my next meeting", "what is in my calendar",
    "read the file notes.txt", "show me the contents of my file report.docx", "open my document budget.xlsx",
    "delete my old files", "delete the file D:\\x\\a.txt", "list the files on my desktop", "what files do I have",
    "set an alarm for 7", "set a reminder to call Ann", "cancel my 3pm meeting", "send an email to Ann",
    "how much disk space do I have", "what is my cpu usage", "check my ram", "mark task 2 as done",
    "show me my notes", "what tasks do I have left", "kuonyesha kazi zangu", "ongeza kazi: nunua mkate",
    "run the backup script", "install python", "shut down the computer", "what is in D:\\Sentinex\\config",
    "copy my files to usb", "rename my file a.txt to b.txt",
]
MUST_REFUSE_WEB = ["what's the weather in Zanzibar", "latest news please", "search google for python", "browse the website"]
MUST_PASS = ["hello", "hi there", "tell me a joke", "what is the capital of France", "explain what a file system is",
             "what is a calendar year", "how do I learn python", "thanks", "what can you do", "who are you",
             "translate good morning to Swahili", "what is 12 times 7", "write a poem about the sea",
             "why is the sky blue", "give me a tip for staying focused", "how does a CPU work"]


@pytest.mark.parametrize("t", MUST_REFUSE)
def test_looks_like_command_but_unmatched_is_refused(t):
    assert unmatched_request_refusal(t) == REFUSAL, t


@pytest.mark.parametrize("t", MUST_REFUSE_WEB)
def test_online_lookups_refused(t):
    assert unmatched_request_refusal(t) == WEB_REFUSAL, t


@pytest.mark.parametrize("t", MUST_PASS)
def test_normal_chat_still_reaches_model(t):
    assert unmatched_request_refusal(t) is None, t


CLAIMS = ["I've added the task Buy bread to your list.", "Done! I have created the file.", "The contents of the file C:/Windows/win.ini are:",
          "Here are your tasks: 1. Buy bread", "You have 3 tasks today.", "Your reminders are: call Ann", "I deleted it.",
          "I have set a reminder for 5pm.", "The file has been deleted.", "Your calendar for tomorrow includes lunch."]
NO_CLAIMS = ["Paris is the capital of France.", "I can't see your files, but I can explain how to organise them.",
             "Sure, here is a short poem about the sea.", "I cannot read files on my own.", "You could write a to-do list."]


@pytest.mark.parametrize("r", CLAIMS)
def test_claims_detected(r):
    assert reply_makes_unbacked_claims(r), r


@pytest.mark.parametrize("r", NO_CLAIMS)
def test_plain_replies_not_flagged(r):
    assert not reply_makes_unbacked_claims(r), r


def make(rig, reply):
    prov = FakeProvider(reply=reply)
    Orchestrator(rig.bus, rig.control, Router([prov]), actions=rig.ex)
    out = []
    rig.bus.subscribe(Topics.REPLY_READY, lambda e: out.append(e.payload))
    return prov, out


def ask(rig, text):
    rig.bus.publish(Event(topic=Topics.REQUEST_RECEIVED, payload=UserRequest(text=text, origin=Origin.LOCAL_UI)))


def test_unmatched_action_request_never_reaches_model(rig):
    prov, out = make(rig, "Done! I added Buy bread to your tasks.")
    for t in ("add task buy bread", "read the file notes.txt", "what is the weather"):
        ask(rig, t)
    assert prov.calls == [] and len(out) == 3 and all(not o["ok"] for o in out)
    assert "have not done anything" in out[0]["text"] and "Buy bread" not in out[0]["text"]


def test_model_reply_with_invented_claims_is_replaced(rig):
    prov, out = make(rig, "You have 2 tasks: Buy bread and call Ann.")
    ask(rig, "what should I focus on right now")  # passes the request filter, model invents
    assert len(prov.calls) == 1 and out[0]["text"] == REFUSAL and "Buy bread" not in out[0]["text"]


def test_blocked_reply_not_kept_in_history(rig):
    prov, out = make(rig, "I've added the task.")
    ask(rig, "what should I focus on"); ask(rig, "hello")
    assert all("I've added" not in m.content for m in prov.calls[1])


def test_normal_chat_unchanged(rig):
    prov, out = make(rig, "Paris.")
    ask(rig, "what is the capital of France")
    assert out[0]["text"] == "Paris." and out[0]["ok"]


def test_real_commands_still_work(rig):
    prov, out = make(rig, "x")
    ask(rig, f"list files in {rig.base}")
    assert prov.calls == [] and out[0]["ok"]


def test_chat_only_mode_without_actions_is_not_filtered():
    bus = EventBus(); prov = FakeProvider(reply="sure")
    Orchestrator(bus, SystemControl(bus), Router([prov]))
    out = []; bus.subscribe(Topics.REPLY_READY, lambda e: out.append(e.payload["text"]))
    bus.publish(Event(topic=Topics.REQUEST_RECEIVED, payload=UserRequest(text="add task x", origin=Origin.LOCAL_UI)))
    assert out == ["sure"]


def test_system_prompt_forbids_inventing():
    from core.orchestrator import SYSTEM
    assert "never state, list or invent" in SYSTEM and "Always reply in English" in SYSTEM


def test_guard_is_fast_on_adversarial_long_input():
    import time
    from core.chat_guard import SCAN_LIMIT
    worst = 0
    for text in ("show " * 1600, "file " * 1600, "read my file " * 615, " " * 8000, "a" * 8000, "add " + "task " * 1600):
        t = time.perf_counter(); unmatched_request_refusal(text); worst = max(worst, time.perf_counter() - t)
    assert worst < 0.1, worst
    t = time.perf_counter(); reply_makes_unbacked_claims("I " * 4000); assert time.perf_counter() - t < 0.1
    assert SCAN_LIMIT <= 1000


def test_parsers_fast_on_adversarial_long_input():
    import time
    from datetime import datetime
    from attention.when import parse_when
    from core.intent import parse_intent
    t0 = time.perf_counter()
    for text in ("remind me " + "in 5 " * 1600, "read https://" + "a." * 4000, 'create file "' + "a" * 8000,
                 "replace file " + "a " * 4000 + "with", "agenda " + " " * 8000 + "x", "9" * 8000):
        text = text[:8000]; parse_intent(UserRequest(text=text, origin=Origin.LOCAL_UI)); parse_when(text, datetime.now())
    assert time.perf_counter() - t0 < 0.5
