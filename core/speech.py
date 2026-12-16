"""Speech-friendly wording. The chat text is never changed; this builds a separate text for the speaker:
no brackets, labels or symbols read aloud, whole sentences, short enough to listen to."""

from __future__ import annotations

import re
from datetime import date, datetime

MAX_SPOKEN_CHARS = 600
_NUM = {1: "one"}  # "one open task", but "2 open tasks"


def _n(n: int) -> str:
    return _NUM.get(n, str(n))


def _sentence(s: str) -> str:
    s = s.strip()
    return s if not s or s[-1] in ".!?" else s + "."


def _join(items: list[str]) -> str:
    """'A, and B' / 'A, B, and C' (the comma before 'and' makes the speaker pause)."""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + ", and " + items[-1]


def clean_for_speech(text: str, max_chars: int = MAX_SPOKEN_CHARS) -> str:
    """Generic fallback: strip markup/symbols, turn line breaks into sentence ends, cap the length."""
    t = re.sub(r"\[[^\]]{0,20}\]\s*", "", text)               # [open], [dir], [truncated] labels
    t = re.sub(r"https?://\S+", "", t)                         # addresses are not read aloud
    t = re.sub(r"[`*_#~|<>{}\[\]\\^]", " ", t)
    t = t.replace("->", " to ").replace("&", " and ").replace("=", " equals ").replace("%", " percent")
    lines = [ln.strip() for ln in t.splitlines() if re.search(r"\w", ln)]
    out = " ".join(_sentence(re.sub(r"\s+", " ", ln)) for ln in lines)
    if len(out) > max_chars:
        cut = out[:max_chars]
        stop = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
        out = (cut[:stop + 1] if stop > 80 else cut.rstrip()) + " The rest is in the chat."
    return out


def _day_phrase(d: date, today: date) -> str:
    delta = (d - today).days
    if delta == 0:
        return "today"
    if delta == 1:
        return "tomorrow"
    return f"on {d.strftime('%A')} {d.day} {d.strftime('%B')}"


def _speak_agenda(data: dict, today: date) -> str:
    ev = data["events"]
    lo, hi = date.fromisoformat(data["from"]), date.fromisoformat(data["to"])
    span = _day_phrase(lo, today) if lo == hi else "that period"
    if not ev:
        return f"You have nothing on your calendar for {span}." if lo == hi else "You have nothing on your calendar in that period."
    parts = []
    for e in ev[:8]:
        d = date.fromisoformat(e["start"][:10])
        when = "all day" if e["all_day"] else f"at {e['start'][11:16]}"
        prefix = "" if lo == hi else (lambda p: p[0].upper() + p[1:])(_day_phrase(d, today)) + ", "
        parts.append(_sentence(f"{prefix}{when}, {e['summary']}") if prefix else _sentence(f"{when[0].upper()}{when[1:]}, {e['summary']}"))
    head = f"You have {_n(len(ev))} event{'s' if len(ev) != 1 else ''} {span}." if lo == hi else f"You have {_n(len(ev))} event{'s' if len(ev) != 1 else ''}."
    more = f" And {len(ev) - 8} more." if len(ev) > 8 else ""
    return head + " " + " ".join(parts) + more


def _due_phrase(iso: str, today: date) -> str:
    d = datetime.fromisoformat(iso)
    return f"{_day_phrase(d.date(), today)} at {d:%H:%M}"


def speech_for(tool: str, ok: bool, data: dict, error: str | None, text: str, today: date | None = None) -> str:
    """Spoken version of a tool result. `text` is the chat text, used only for the generic fallback."""
    today = today or date.today()
    if not ok:
        return clean_for_speech(text)
    if tool == "list_tasks":
        open_t = [t for t in data["tasks"] if t["status"] != "done"]  # open, due soon, overdue
        done = len(data["tasks"]) - len(open_t)
        tail = f" {_n(done).capitalize()} more {'is' if done == 1 else 'are'} done." if done and open_t else ""
        if not open_t:
            return "You have no open tasks." + (f" {_n(done).capitalize()} {'is' if done == 1 else 'are'} done." if done else "")
        items = [t["text"] + (", overdue" if t["status"] == "overdue" else
                              f", due {_day_phrase(date.fromisoformat(t['due']), today)}" if t.get("due") else "") for t in open_t]
        if len(open_t) == 1:
            return f"You have one open task: {_sentence(items[0])}" + tail
        return f"You have {_n(len(open_t))} open tasks: {_sentence(_join(items))}" + tail
    if tool == "read_agenda":
        return _speak_agenda(data, today)
    if tool == "add_reminder":
        return f"Okay. I will remind you to {data['text']}, {_due_phrase(data['due'], today)}."
    if tool == "list_reminders":
        r = data["reminders"]
        if not r:
            return "You have no pending reminders."
        items = [f"{x['text']}, {_due_phrase(x['due'], today)}" for x in r[:8]]
        word = "reminder" if len(r) == 1 else "reminders"
        return f"You have {_n(len(r))} {word}: {_sentence(_join(items))}"
    if tool == "cancel_reminder":
        return f"Cancelled reminder {data['id']}."
    if tool == "system_status":
        free = ", and ".join("%s has %g gigabytes free" % (k.strip(":\\/"), v) for k, v in data["free_gb"].items())
        return (f"The processor is at {data['cpu_percent']:.0f} percent. Memory use is {data['ram_used_gb']} of "
                f"{data['ram_total_gb']} gigabytes." + (f" {free[0].upper()}{free[1:]}." if free else ""))
    if tool == "remember":
        return f"Saved as note {data['id']}."
    if tool == "recall":
        n = data["notes"]
        if not n:
            return "I don't have any notes about that."
        items = [x["text"] for x in n[:5]]
        return f"I found {_n(len(n))} note{'s' if len(n) != 1 else ''}: {_sentence(_join(items))}"
    if tool == "forget":
        return f"Forgot note {data['id']}."
    if tool == "list_folder":
        its = data["items"]
        names = ", ".join(i["name"] for i in its[:5])
        return f"That folder has {_n(len(its))} items." + (f" The first are {names}." if its else "") + (" The full list is in the chat." if len(its) > 5 else "")
    if tool == "find_files":
        m = data["matches"]
        return "I found no matches." if not m else f"I found {_n(len(m))} match{'es' if len(m) != 1 else ''}. The list is in the chat."
    if tool == "read_text_file":
        return clean_for_speech(data["text"])
    if tool == "mic_test":
        return clean_for_speech(data["text"])
    return clean_for_speech(text)
