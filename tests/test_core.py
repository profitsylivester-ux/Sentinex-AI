import pytest
from pydantic import ValidationError

from core.bus import EventBus
from core.types import ActionRequest, Decision, Event, Origin, Outcome, Tier, UserRequest


def test_user_request_validates():
    r = UserRequest(text="hello", origin=Origin.LOCAL_UI)
    assert r.id and r.language == "en"
    with pytest.raises(ValidationError):
        UserRequest(text="", origin=Origin.LOCAL_UI)
    with pytest.raises(ValidationError):
        UserRequest(text="x", origin="hacker")


def test_models_are_frozen_and_strict():
    a = ActionRequest(tool="open_app", origin=Origin.REMOTE)
    with pytest.raises(ValidationError):
        a.tool = "delete"  # frozen
    with pytest.raises(ValidationError):
        Decision(outcome=Outcome.ALLOW, tier=Tier.READ_ONLY, rule_id="r", explanation="e", extra=1)


def test_bus_delivers_and_isolates_errors():
    bus = EventBus()
    got, star = [], []

    def boom(_):
        raise RuntimeError("bad handler")

    bus.subscribe("t", boom)
    bus.subscribe("t", got.append)
    bus.subscribe("*", star.append)
    n = bus.publish(Event(topic="t", payload=1))
    assert n == 2 and len(got) == 1 and len(star) == 1


def test_bus_unsubscribe():
    bus = EventBus()
    got = []
    sub = bus.subscribe("t", got.append)
    sub.cancel()
    bus.publish(Event(topic="t"))
    assert got == []


def test_settings_defaults_and_roundtrip(tmp_path):
    from core.settings import Settings, SettingsStore
    s = SettingsStore(tmp_path / "settings.json")
    d = s.load()
    assert d.auto_enable_mic is False and d.transcript_retention is False  # locked defaults
    s.save(d.model_copy(update={"language": "sw", "voice": "male"}))
    assert s.load().language == "sw"


def test_settings_corrupt_file_falls_back(tmp_path):
    from core.settings import SettingsStore
    p = tmp_path / "settings.json"
    p.write_text('{"auto_enable_mic": "maybe"', encoding="utf-8")
    assert SettingsStore(p).load().auto_enable_mic is False
    assert (tmp_path / "settings.invalid.json").exists()
