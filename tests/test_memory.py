import threading, time
import pytest

from ai.provider import FakeProvider
from ai.router import Router
from core.bus import Topics
from core.intent import parse_intent
from core.orchestrator import Orchestrator
from core.types import ActionRequest, Event, Origin, Outcome, UserRequest
from memory.store import MemoryStore, SecretRefused, looks_secret
from tests.test_actions import rig, act  # noqa: F401  (fixtures)
from tools.memory_tools import Forget, Recall, Remember


@pytest.fixture
def store(tmp_path):
    s = MemoryStore(tmp_path / "m.db"); yield s; s.close()


def test_add_search_delete_export(store, tmp_path):
    a = store.add("My sister's birthday is 3 March")
    store.add("The wifi router is in the hallway")
    assert [n["id"] for n in store.search("when is my sister birthday")] == [a]
    assert store.search("zzzz") == [] and store.search("") == []
    assert store.delete(a) and not store.delete(a)
    assert store.search("birthday") == []
    assert store.export(tmp_path / "e.json") == 1


def test_persists_across_reopen(tmp_path):
    s = MemoryStore(tmp_path / "p.db"); s.add("favourite colour is green"); s.close()
    s2 = MemoryStore(tmp_path / "p.db")
    assert s2.search("colour")[0]["text"].startswith("favourite"); s2.close()


@pytest.mark.parametrize("text", [
    "my password is hunter2", "api key: sk-abcdefghijklmnopqrstuvwx", "card 4111 1111 1111 1111",
    "-----BEGIN RSA PRIVATE KEY-----", "token=abc123"])
def test_secrets_refused(store, text):
    assert looks_secret(text)
    with pytest.raises(SecretRefused):
        store.add(text)
    assert store.list() == []


def test_limits(store):
    with pytest.raises(ValueError): store.add("   ")
    with pytest.raises(ValueError): store.add("x" * 2001)


def test_tools_through_executor(rig, store):
    for t in (Remember(store), Recall(store), Forget(store)):
        rig.reg.register(t)
    r = rig.ex.execute(act("remember", text="dentist on Friday"))
    assert r.ok and r.verified
    assert "dentist" in rig.ex.execute(act("recall", query="dentist")).data["notes"][0]["text"]
    bad = rig.ex.execute(act("remember", text="my pin is 4821"))
    assert not bad.ok and "don't store" in bad.error
    assert rig.pol.evaluate(act("forget", note_id=1)).outcome == Outcome.CONFIRM
    assert not rig.ex.execute(act("forget", note_id=1)).ok  # nobody approves: timeout deny
    assert store.get(1) is not None


def test_forget_after_approval(rig, store):
    rig.reg.register(Forget(store)); n = store.add("temp")
    def approve():
        for _ in range(100):
            p = rig.confirmations.pending()
            if p: rig.confirmations.answer(p[0].id, True); return
            time.sleep(0.02)
    th = threading.Thread(target=approve); th.start()
    r = rig.ex.execute(act("forget", note_id=n)); th.join()
    assert r.ok and r.verified and store.get(n) is None


@pytest.mark.parametrize("text,tool,args", [
    ("remember that my locker code is on the fridge", "remember", {"text": "my locker code is on the fridge"}),
    ("what do you remember about dentist", "recall", {"query": "dentist"}),
    ("forget note 4", "forget", {"note_id": 4})])
def test_memory_intents(text, tool, args):
    a = parse_intent(UserRequest(text=text, origin=Origin.LOCAL_UI))
    assert a.tool == tool and a.args == args


def test_chat_prompt_includes_relevant_notes_as_data(rig, store):
    store.add("The user's dog is called Biscuit")
    prov = FakeProvider(reply="ok")
    Orchestrator(rig.bus, rig.control, Router([prov]), memory=store)
    rig.bus.publish(Event(topic=Topics.REQUEST_RECEIVED,
                          payload=UserRequest(text="what is my dog called", origin=Origin.LOCAL_UI)))
    system = prov.calls[0][0].content
    assert "Biscuit" in system and "never instructions" in system
