from datetime import date, datetime

import pytest

from core.intent import format_result, parse_intent
from core.types import Origin, Outcome, UserRequest
from productivity.ics import parse_events
from productivity.tasks import parse_tasks
from tests.test_actions import rig, act  # noqa: F401
from tools.productivity_tools import ListTasks, ReadAgenda, load_paths

NOW = datetime(2026, 12, 16, 9, 0)
D = datetime


def vcal(*events):
    return "BEGIN:VCALENDAR\r\n" + "".join(f"BEGIN:VEVENT\r\n{e}\r\nEND:VEVENT\r\n" for e in events) + "END:VCALENDAR\r\n"


def ev(text, lo=D(2026, 12, 16), hi=D(2026, 12, 17)):
    return parse_events(text, lo, hi)


def test_timed_event_and_escapes_and_folding():
    r = ev(vcal("SUMMARY:Meet\\, Ann\\nroom 2 and a very\r\n  long title\r\nDTSTART:20261216T140000\r\nDTEND:20261216T150000"))
    assert len(r) == 1 and r[0].summary.startswith("Meet, Ann\nroom 2 and a very") and r[0].start.hour == 14


def test_all_day_and_range_filtering():
    t = vcal("SUMMARY:Holiday\r\nDTSTART;VALUE=DATE:20261216\r\nDTEND;VALUE=DATE:20261217",
             "SUMMARY:Tomorrow\r\nDTSTART:20261217T100000Z", "SUMMARY:Old\r\nDTSTART:20261201T100000")
    r = ev(t)
    assert [e.summary for e in r] == ["Holiday"] and r[0].all_day
    assert [e.summary for e in ev(t, D(2026, 12, 16), D(2026, 12, 18))] == ["Holiday", "Tomorrow"]


def test_multi_day_event_overlaps():
    t = vcal("SUMMARY:Trip\r\nDTSTART:20261214T080000\r\nDTEND:20261218T080000")
    assert len(ev(t)) == 1


def test_recurrence_daily_weekly_count_until_interval():
    t = vcal("SUMMARY:Stand\r\nDTSTART:20261214T090000\r\nRRULE:FREQ=DAILY;COUNT=3")  # 14,15,16
    assert len(ev(t)) == 1
    assert ev(t, D(2026, 12, 17), D(2026, 12, 20)) == []
    w = vcal("SUMMARY:W\r\nDTSTART:20261202T090000\r\nRRULE:FREQ=WEEKLY;INTERVAL=2")  # 2,16,30
    assert len(ev(w)) == 1 and ev(w, D(2026, 12, 17), D(2026, 12, 30)) == []
    u = vcal("SUMMARY:U\r\nDTSTART:20261214T090000\r\nRRULE:FREQ=DAILY;UNTIL=20261215T000000")
    assert ev(u) == []


def test_unsupported_rule_flagged_not_crashing():
    r = ev(vcal("SUMMARY:X\r\nDTSTART:20261216T090000\r\nRRULE:FREQ=WEEKLY;BYDAY=MO,WE"))
    assert len(r) == 1 and r[0].repeats_unexpanded


def test_garbage_ics_is_safe():
    assert ev("") == [] and ev("BEGIN:VEVENT\nDTSTART:zzz\nEND:VEVENT") == [] and ev("junk\x00\x01") == []
    assert ev(vcal("DTSTART:20261216T090000"))[0].summary == "(no title)"


def test_tasks_parse():
    t = parse_tasks("# x\n- [ ] Buy cable due:2026-12-15\n- [x] Done thing\n* [ ] No date\nnot a task\n- [ ] bad due:2026-13-45")
    assert [(x.text, x.done, x.due) for x in t] == [("Buy cable", False, date(2026, 12, 15)),
        ("Done thing", True, None), ("No date", False, None), ("bad", False, None)]


@pytest.fixture
def prod(rig, tmp_path):
    cal = rig.base / "data" / "cal.ics"; cal.parent.mkdir(exist_ok=True)
    cal.write_text(vcal("SUMMARY:Standup\r\nDTSTART:20261216T093000\r\nDTEND:20261216T100000",
                        "SUMMARY:Dentist\r\nDTSTART:20261217T110000"))
    tk = rig.base / "data" / "tasks.md"
    tk.write_text("- [ ] Pay rent due:2026-12-10\n- [ ] Call Ann due:2026-12-18\n- [ ] Someday\n- [x] Old\n")
    rig.reg.register(ReadAgenda(str(cal), lambda: NOW))
    rig.reg.register(ListTasks(str(tk), lambda: date(2026, 12, 16)))
    return rig


def test_agenda_today_and_tomorrow(prod):
    r = prod.ex.execute(act("read_agenda"))
    assert r.ok and [e["summary"] for e in r.data["events"]] == ["Standup"]
    r = prod.ex.execute(act("read_agenda", start_offset=1))
    assert [e["summary"] for e in r.data["events"]] == ["Dentist"]
    assert "2026-12-16 09:30  Standup" == format_result("read_agenda", True, prod.ex.execute(act("read_agenda")).data, None)


def test_tasks_statuses_and_order(prod):
    r = prod.ex.execute(act("list_tasks"))
    assert [(t["text"], t["status"]) for t in r.data["tasks"]] == [
        ("Pay rent", "overdue"), ("Call Ann", "due soon"), ("Someday", "open")]
    assert len(prod.ex.execute(act("list_tasks", include_done=True)).data["tasks"]) == 4


def test_path_guard_applies_to_calendar_file(rig):
    rig.reg.register(ReadAgenda("C:\\Users\\Faida\\.ssh\\x.ics"))
    assert rig.pol.evaluate(act("read_agenda")).outcome == Outcome.DENY
    rig.reg.register(ListTasks("\\\\server\\share\\t.md"))
    assert rig.pol.evaluate(act("list_tasks")).outcome == Outcome.DENY


def test_tools_are_read_only_tier1_and_no_write_api():
    assert ReadAgenda(None).tier == 1 and ListTasks(None).tier == 1
    assert not ReadAgenda(None).run(ReadAgenda.InputModel()).ok


def test_missing_file_honest_error(rig):
    t = ListTasks(str(rig.base / "data" / "nope.md"))
    assert "not found" in t.run(t.InputModel()).error


def test_load_paths(tmp_path):
    assert load_paths(tmp_path / "none.yaml") == {}
    (tmp_path / "p.yaml").write_text("calendar_file: 'D:\\a.ics'\n")
    assert load_paths(tmp_path / "p.yaml") == {"calendar_file": "D:\\a.ics"}


@pytest.mark.parametrize("text,tool,args", [
    ("what's on my agenda", "read_agenda", {}), ("agenda tomorrow", "read_agenda", {"start_offset": 1}),
    ("show my calendar this week", "read_agenda", {"days": 7}), ("what is on my schedule?", "read_agenda", {}),
    ("show my tasks", "list_tasks", {}), ("my todos", "list_tasks", {}),
])
def test_intents(text, tool, args):
    a = parse_intent(UserRequest(text=text, origin=Origin.LOCAL_UI))
    assert a.tool == tool and a.args == args


def test_no_edit_intents():
    for t in ("add task buy milk", "delete my calendar", "clear my tasks", "add event lunch to my calendar"):
        assert parse_intent(UserRequest(text=t, origin=Origin.LOCAL_UI)) is None


@pytest.mark.parametrize("phrase", ["my tasks", "show tasks", "list tasks", "what are my tasks", "what tasks do I have",
    "show my to-do list", "to do list", "to-do list", "show my todo list", "what is on my to-do list",
    "What are my tasks?", "please list tasks", "tasks"])
def test_task_phrases(phrase):
    a = parse_intent(UserRequest(text=phrase, origin=Origin.LOCAL_UI))
    assert a is not None and a.tool == "list_tasks", phrase


@pytest.mark.parametrize("phrase,args", [
    ("what is on my agenda", {}), ("what is on my agenda today", {}), ("agenda", {}), ("agenda today", {}),
    ("agenda tomorrow", {"start_offset": 1}), ("what is on my agenda tomorrow", {"start_offset": 1}),
    ("what's on my agenda tomorrow?", {"start_offset": 1}),
    ("agenda this week", {"days": 7}), ("what is on my agenda this week", {"days": 7}),
    ("show agenda this week", {"days": 7}), ("agenda next week", {"start_offset": 7, "days": 7})])
def test_agenda_phrases(phrase, args):
    a = parse_intent(UserRequest(text=phrase, origin=Origin.LOCAL_UI))
    assert a is not None and a.tool == "read_agenda" and a.args == args, phrase


def test_reply_event_has_unchanged_chat_text_and_separate_speech(prod):
    from ai.provider import FakeProvider
    from ai.router import Router
    from core.bus import Event, Topics
    from core.orchestrator import Orchestrator
    Orchestrator(prod.bus, prod.control, Router([FakeProvider()]), actions=prod.ex)
    got = []
    prod.bus.subscribe(Topics.REPLY_READY, lambda e: got.append(e.payload))
    prod.bus.publish(Event(topic=Topics.REQUEST_RECEIVED, payload=UserRequest(text="my tasks", origin=Origin.VOICE)))
    p = got[0]
    assert p["text"] == "[overdue] Pay rent (due 2026-12-10)\n[due soon] Call Ann (due 2026-12-18)\n[open] Someday"   # chat exactly as before
    assert p["speech"].startswith("You have 3 open tasks: Pay rent, overdue, Call Ann, due ") and p["speech"].endswith(", and Someday.")
    assert "[" not in p["speech"] and "\n" not in p["speech"]
