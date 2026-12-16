import itertools

import pytest

from core.bus import EventBus
from voice.state import IllegalTransition, VoiceState as S, VoiceStateMachine, _ALLOWED


@pytest.fixture
def sm():
    bus = EventBus()
    m = VoiceStateMachine(bus)
    m.events = []
    bus.subscribe("voice.state", m.events.append)
    return m


def at(sm, *path):
    for s in path:
        sm.go(s)
    sm.events.clear()


def test_starts_off_and_publishes_nothing(sm):
    assert sm.state == S.OFF and sm.events == []


@pytest.mark.parametrize("a,b", [(a, b) for a, b in itertools.product(S, S) if a != b])
def test_every_pair_matches_table(a, b):
    paths = {S.OFF: [], S.IDLE: [S.IDLE], S.WAKE: [S.IDLE, S.WAKE],
             S.LISTENING: [S.IDLE, S.LISTENING], S.THINKING: [S.IDLE, S.LISTENING, S.THINKING],
             S.SPEAKING: [S.IDLE, S.LISTENING, S.THINKING, S.SPEAKING]}
    m = VoiceStateMachine(EventBus())
    for s in paths[a]:
        m.go(s)
    assert m.state == a
    if b in _ALLOWED[a]:
        assert m.go(b) is True and m.state == b
    else:
        with pytest.raises(IllegalTransition):
            m.go(b)
        assert m.state == a


def test_publishes_payload(sm):
    sm.go(S.IDLE, "enabled")
    p = sm.events[0].payload
    assert p == {"state": "IDLE", "previous": "OFF", "reason": "enabled"}


def test_same_state_is_noop(sm):
    at(sm, S.IDLE)
    assert sm.go(S.IDLE) is False and sm.events == []


def test_illegal_move_publishes_nothing(sm):
    with pytest.raises(IllegalTransition):
        sm.go(S.SPEAKING)
    assert sm.events == [] and sm.state == S.OFF


def test_full_turn_and_barge_in(sm):
    for s in (S.IDLE, S.LISTENING, S.THINKING, S.SPEAKING, S.LISTENING):
        sm.go(s)
    assert sm.state == S.LISTENING and len(sm.events) == 5


@pytest.mark.parametrize("start", [S.IDLE, S.WAKE, S.LISTENING, S.THINKING, S.SPEAKING])
def test_force_off_from_anywhere(start):
    m = VoiceStateMachine(EventBus())
    path = {S.IDLE: [S.IDLE], S.WAKE: [S.IDLE, S.WAKE], S.LISTENING: [S.IDLE, S.LISTENING],
            S.THINKING: [S.IDLE, S.LISTENING, S.THINKING],
            S.SPEAKING: [S.IDLE, S.LISTENING, S.THINKING, S.SPEAKING]}[start]
    for s in path:
        m.go(s)
    assert m.force_off("estop") is True and m.state == S.OFF
