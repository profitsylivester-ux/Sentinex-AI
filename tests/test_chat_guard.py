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


def _prompt(name="Faida"):
    prov = FakeProvider(reply="Hi!")
    bus = EventBus()
    Orchestrator(bus, SystemControl(bus), Router([prov]), user_name=name)
    bus.publish(Event(topic=Topics.REQUEST_RECEIVED, payload=UserRequest(text="hi", origin=Origin.LOCAL_UI)))
    return prov.calls[0][0].content


def test_system_prompt_rules():
    p = _prompt()
    assert "never state, list or invent them" in p and "never\nsay" not in p
    assert "say or imply that you did something" in p                       # no claimed actions
    assert "Always reply in English unless Faida writes in Swahili, then reply in Swahili." in p
    assert "Faida" in p and "one or two sentences" in p and "no markdown" in p
    assert "functioning as intended" in p and "Never describe yourself" in p  # named only as a banned phrase


def test_prompt_uses_configured_name_and_survives_odd_names():
    assert "Amina" in _prompt("Amina") and "Faida" not in _prompt("Amina")
    p = _prompt("{x} {0} %s")           # braces in a name must not break formatting
    assert "{x} {0} %s" in p
    assert "there" in _prompt("")       # empty name falls back


# ---- voice: unclear transcripts never reach the chat model
from core.voice_guard import DIDNT_CATCH, voice_unclear


@pytest.mark.parametrize("text,lp,ns,unclear", [
    ("Trial.", -0.4, 0.02, True), ("trial", None, None, True), ("Tests", -0.3, 0.1, True), ("", None, None, True), ("...", -0.2, 0.1, True),
    ("hello", -0.3, 0.05, False), ("Thanks.", -0.5, 0.05, False), ("asante", -0.6, 0.1, False), ("test", None, None, False),
    ("what is the capital of France", -0.4, 0.05, False), ("tell me a joke", None, None, False),
    ("what is the capital of France", -1.3, 0.05, True),   # low confidence
    ("tell me a joke", -0.5, 0.8, True),                   # probably not speech
    ("how are you", -1.0, 0.6, False)])                    # exactly at the limits is still accepted
def test_voice_unclear_rules(text, lp, ns, unclear):
    assert voice_unclear(text, lp, ns) is unclear


def _voice_ask(rig, text, **kw):
    prov = FakeProvider(reply="Sure thing.")
    Orchestrator(rig.bus, rig.control, Router([prov]), actions=rig.ex)
    out = []
    rig.bus.subscribe(Topics.REPLY_READY, lambda e: out.append(e.payload))
    rig.bus.publish(Event(topic=Topics.REQUEST_RECEIVED, payload=UserRequest(text=text, origin=Origin.VOICE, **kw)))
    return prov, out


def test_unrelated_single_word_from_voice_gets_didnt_catch_not_chat(rig):
    prov, out = _voice_ask(rig, "Trial.", stt_logprob=-0.4, stt_no_speech=0.02)
    assert prov.calls == [] and out[0]["text"] == DIDNT_CATCH == "I didn't catch that. Please say it again." and not out[0]["ok"]


def test_low_confidence_voice_chat_is_not_answered(rig):
    prov, out = _voice_ask(rig, "tell me a joke", stt_logprob=-1.4)
    assert prov.calls == [] and out[0]["text"] == DIDNT_CATCH


def test_matched_command_still_acts_when_confidence_is_low(rig):
    prov, out = _voice_ask(rig, "status", stt_logprob=-1.4)
    assert prov.calls == [] and "CPU" in out[0]["text"]


def test_clear_voice_chat_and_typed_one_word_still_reach_model(rig):
    prov, out = _voice_ask(rig, "tell me a joke", stt_logprob=-0.4, stt_no_speech=0.05)
    assert len(prov.calls) == 1 and out[0]["text"] == "Sure thing."
    prov2 = FakeProvider(reply="typed ok")
    Orchestrator(rig.bus, rig.control, Router([prov2]), actions=rig.ex)
    rig.bus.publish(Event(topic=Topics.REQUEST_RECEIVED, payload=UserRequest(text="trial", origin=Origin.LOCAL_UI)))
    assert len(prov2.calls) == 1            # the rule is for speech only; typing is exact


def test_voice_service_passes_confidence_to_the_request(tmp_path):
    from tests.test_voice_choice import _service
    svc, stt, reqs = _service(tmp_path, False)
    stt._lp, stt._ns = -0.42, 0.07
    svc.start_listening(); svc.begin_capture(blocking=True)
    r = reqs[0].payload
    assert r.stt_logprob == -0.42 and r.stt_no_speech == 0.07
