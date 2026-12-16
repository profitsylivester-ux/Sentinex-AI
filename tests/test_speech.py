"""Spoken wording is separate from chat text; chat text must stay exactly as it was."""
from datetime import date

from core.intent import format_result
from core.speech import clean_for_speech, speech_for

TODAY = date(2026, 12, 17)
T2 = {"tasks": [{"status": "open", "text": "Buy milk", "due": None}, {"status": "open", "text": "Finish Sentinex tests", "due": None}]}


def sp(tool, data, today=TODAY, ok=True, error=None, text=""):
    return speech_for(tool, ok, data, error, text, today)


def test_tasks_speech_matches_the_requested_wording():
    assert sp("list_tasks", T2) == "You have 2 open tasks: Buy milk, and Finish Sentinex tests."
    assert sp("list_tasks", {"tasks": T2["tasks"][:1]}) == "You have one open task: Buy milk."
    assert sp("list_tasks", {"tasks": []}) == "You have no open tasks."
    three = {"tasks": T2["tasks"] + [{"status": "open", "text": "Call Sam", "due": None}]}
    assert sp("list_tasks", three) == "You have 3 open tasks: Buy milk, Finish Sentinex tests, and Call Sam."


def test_tasks_speech_mentions_overdue_and_due_dates_and_done():
    d = {"tasks": [{"status": "overdue", "text": "Pay rent", "due": "2026-12-01"},
                   {"status": "due soon", "text": "Send report", "due": "2026-12-18"},
                   {"status": "done", "text": "Old", "due": None}]}
    s = sp("list_tasks", d)
    assert "2 open tasks: Pay rent, overdue, and Send report, due tomorrow." in s and "One more is done." in s


def test_chat_text_is_unchanged():
    assert format_result("list_tasks", True, T2, None) == "[open] Buy milk\n[open] Finish Sentinex tests"
    assert format_result("list_tasks", True, {"tasks": []}, None) == "No open tasks."


def test_no_symbols_or_labels_in_any_speech():
    ev = {"from": "2026-12-18", "to": "2026-12-18", "events": [{"summary": "Test meeting", "start": "2026-12-18T10:00:00", "all_day": False, "unexpanded": True}]}
    outs = [sp("list_tasks", T2), sp("read_agenda", ev),
            sp("list_reminders", {"reminders": [{"id": 3, "due": "2026-12-17T15:30", "text": "call Sam"}]}),
            sp("add_reminder", {"id": 3, "due": "2026-12-17T15:30", "text": "call Sam"}),
            sp("system_status", {"cpu_percent": 12.0, "ram_used_gb": 8.1, "ram_total_gb": 31.7, "free_gb": {"C:\\": 33.5, "D:\\": 70.8}}),
            sp("recall", {"notes": [{"id": 1, "text": "my dog is Biscuit"}]}), sp("remember", {"id": 4})]
    for o in outs:
        assert not any(ch in o for ch in "[]#*_`|<>\\{}=%"), o


def test_agenda_speech():
    ev = {"from": "2026-12-18", "to": "2026-12-18", "events": [{"summary": "Test meeting", "start": "2026-12-18T10:00:00", "all_day": False, "unexpanded": False}]}
    s = sp("read_agenda", ev)
    assert s == "You have one event tomorrow. At 10:00, Test meeting."
    assert sp("read_agenda", {"from": "2026-12-17", "to": "2026-12-17", "events": []}) == "You have nothing on your calendar for today."
    week = {"from": "2026-12-17", "to": "2026-12-23", "events": [dict(ev["events"][0], start="2026-12-19T09:30:00"),
                                                                 dict(ev["events"][0], summary="Holiday", start="2026-12-20T00:00:00", all_day=True)]}
    w = sp("read_agenda", week)
    assert "On Saturday 19 December, at 09:30, Test meeting." in w and "On Sunday 20 December, all day, Holiday." in w


def test_reminders_status_memory_speech():
    assert sp("add_reminder", {"id": 3, "due": "2026-12-17T15:30", "text": "call Sam"}) == "Okay. I will remind you to call Sam, today at 15:30."
    assert sp("list_reminders", {"reminders": []}) == "You have no pending reminders."
    assert sp("list_reminders", {"reminders": [{"id": 1, "due": "2026-12-18T08:00", "text": "stretch"}]}) == "You have one reminder: stretch, tomorrow at 08:00."
    s = sp("system_status", {"cpu_percent": 12.4, "ram_used_gb": 8.1, "ram_total_gb": 31.7, "free_gb": {"C:\\": 33.5, "D:\\": 70.8}})
    assert s == "The processor is at 12 percent. Memory use is 8.1 of 31.7 gigabytes. C has 33.5 gigabytes free, and D has 70.8 gigabytes free."
    assert sp("recall", {"notes": []}) == "I don't have any notes about that."
    assert sp("recall", {"notes": [{"id": 1, "text": "my dog is Biscuit"}]}) == "I found one note: my dog is Biscuit."
    assert sp("remember", {"id": 4}) == "Saved as note 4."


def test_generic_cleaning_and_caps():
    assert clean_for_speech("[dir] a\n[open] Buy milk\nsee https://x.org/a ok") == "a. Buy milk. see ok."
    long = "Sentence number one is here. " * 100
    out = clean_for_speech(long)
    assert len(out) < 700 and out.endswith("The rest is in the chat.")
    assert clean_for_speech("") == ""


def test_failure_speech_is_plain():
    assert sp("read_text_file", {}, ok=False, error="denied", text="I couldn't do that. denied") == "I couldn't do that. denied."
