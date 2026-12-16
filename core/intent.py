"""Rule-based intent parsing. Deterministic; no LLM decides what action to run."""

from __future__ import annotations

import re
from datetime import datetime

from core.types import ActionRequest, UserRequest

_PATH = r"""(?:"([^"]+)"|'([^']+)'|([A-Za-z]:[\\/][^\s"']*))"""
_LIST = re.compile(rf"^(?:please )?(?:list|show)(?: me)?(?: the)?(?: (?:files|contents|folders?))?(?: (?:in|of))?\s+{_PATH}\s*$", re.I)
_READ = re.compile(rf"^(?:please )?(?:read|open|cat|show)(?: me)?(?: the)?(?: file)?\s+{_PATH}\s*$", re.I)
_FIND = re.compile(rf"^(?:please )?find(?: files)?\s+(\S+)\s+(?:in|under)\s+{_PATH}\s*$", re.I)
_REMEMBER = re.compile(r"^(?:please )?remember(?: that)?\s+(.+)$", re.I | re.S)
_RECALL = re.compile(r"^(?:what do you (?:remember|know) about|do you remember|recall)\s+(.+)$", re.I)
_FORGET = re.compile(r"^forget (?:memory|note)\s+#?(\d+)$", re.I)
_WRITE = re.compile(rf"^(?:please )?(?:create|make|write)(?: a)?(?: new)?(?: text)? file\s+{_PATH}\s+(?:with|containing)\s+(.+)$", re.I | re.S)
_REPLACE = re.compile(rf"^(?:please )?replace(?: the)?(?: contents? of)?(?: file)?\s+{_PATH}\s+with\s+(.+)$", re.I | re.S)
_MKDIR = re.compile(rf"^(?:please )?(?:create|make)(?: a)?(?: new)? folder\s+{_PATH}\s*$", re.I)
_OPEN = re.compile(r"^(?:please )?(?:open|launch|start)\s+(notepad|calculator|calc|paint|explorer|file explorer)\s*$", re.I)
_URL = r"(https?://[^\s\"'<>]+)"
_WEB_FETCH = re.compile(rf"^(?:please )?(?:read|fetch|get)(?: the)?(?: page)?\s+{_URL}\s*$", re.I)
_WEB_SUM = re.compile(rf"^(?:please )?summari[sz]e(?: the)?(?: page)?\s+{_URL}\s*$", re.I)
_WEB_OPEN = re.compile(rf"^(?:please )?(?:open|go to|browse)\s+{_URL}\s*$", re.I)
_AGENDA = re.compile(r"^(?:please )?(?:what(?:'s| is| are) (?:on )?my (?:agenda|calendar|schedule)|(?:show|read|list)(?: me)?(?: my| the)? (?:agenda|calendar|schedule)|my (?:agenda|calendar|schedule)|agenda)(?:\s+(today|tomorrow|this week|next week))?\s*$", re.I)
_TASKS = re.compile(r"^(?:please )?(?:(?:show|list|read)(?: me)?(?: all)?(?: my| the)? (?:tasks?|task list|to[- ]?dos??|to[- ]?dos? list)|my (?:tasks?|task list|to[- ]?dos??|to[- ]?dos? list)|what(?:'s| is| are) (?:on )?my (?:tasks?|to[- ]?dos??|to[- ]?dos? list|task list)|what (?:tasks?|to[- ]?dos??) do i have|to[- ]?dos? list|tasks?)\s*$", re.I)
_REMIND = re.compile(r"^(?:please )?remind me\s+(.+)$", re.I | re.S)
_REMS = re.compile(r"^(?:please )?(?:(?:show|list|read)(?: me)?(?: all)?(?: my| the)? (?:pending |upcoming )?reminders?|my reminders?|reminders?|what reminders? (?:do i have|are (?:set|pending))|do i have any reminders?)\s*$", re.I)
_CANCEL_REM = re.compile(r"^(?:please )?(?:cancel|delete|remove) reminder\s+#?(\d+)$", re.I)
_now = datetime.now  # replaced in tests
_BAD_SCHEME = re.compile(r"^(?:please )?(?:read|open|fetch|get|show|cat|view|load|summari[sz]e|go to|browse)\b.*?\b((?:file|ftp|ftps|data|javascript|vbscript|about|chrome|ms-[a-z]+):\S*|http://\S*)", re.I | re.S)
_MICTEST = re.compile(r"^(?:please )?(?:(?:mic|microphone) test|test (?:my |the )?(?:mic|microphone)|check (?:my |the )?(?:mic|microphone))$", re.I)
_STATUS = re.compile(r"^(?:please )?(?:system status|how is my pc|pc status|status)\s*[.!?]*$", re.I)


def _p(m: re.Match, start: int, end: int | None = None) -> str:
    return next(g for g in m.groups()[start:end] if g)


_WAKE = re.compile(r"^(?:(?:hey|ok|okay|hi)[ ,]+)?sentinex[\s,:.!-]+", re.I)


def normalise(text: str) -> str:
    """Speech-to-text tidy-up before matching: collapse spaces, drop a leading 'Sentinex,', strip
    sentence punctuation at both ends. Case is handled by the case-insensitive patterns, and the
    inner text (notes, paths, quotes) is left untouched."""
    t = " ".join(text.split())
    t = _WAKE.sub("", t)
    return t.strip(" .,!?;:").strip()


def parse_intent(req: UserRequest) -> ActionRequest | None:
    t = normalise(req.text)
    a = _parse(req, t)
    if a is None and "," in t:  # dictation often adds commas: "agenda, tomorrow"
        a = _parse(req, " ".join(t.replace(",", " ").split()))
    return a


def _parse(req: UserRequest, t: str) -> ActionRequest | None:
    mk = lambda tool, **args: ActionRequest(tool=tool, args=args, reason=f"User asked: {t[:80]}", origin=req.origin)
    if m := _BAD_SCHEME.match(t):  # never reaches the chat model; policy denies with a clear reason
        return mk("fetch_page", url=m.group(1)[:500])
    if _MICTEST.match(t):
        return mk("mic_test")
    if m := _AGENDA.match(t):
        w = (m.group(1) or "today").lower()
        return mk("read_agenda", **{"today": {}, "tomorrow": {"start_offset": 1}, "this week": {"days": 7},
                                    "next week": {"start_offset": 7, "days": 7}}[w])
    if _TASKS.match(t):
        return mk("list_tasks")
    if m := _CANCEL_REM.match(t):
        return mk("cancel_reminder", reminder_id=int(m.group(1)))
    if _REMS.match(t):
        return mk("list_reminders")
    if m := _REMIND.match(t):
        from attention.when import parse_when
        w = parse_when(m.group(1).strip(), _now())
        if w is None:  # honest failure from the tool instead of a chatty model claiming success
            return mk("add_reminder", text=m.group(1).strip()[:300], due="invalid-time")
        return mk("add_reminder", text=w[1][:300], due=w[0].isoformat(timespec="seconds"))
    if m := _WEB_SUM.match(t):
        return mk("fetch_page", url=m.group(1), summarize=True)
    if m := _WEB_FETCH.match(t):
        return mk("fetch_page", url=m.group(1))
    if m := _WEB_OPEN.match(t):
        return mk("open_url", url=m.group(1))
    if m := _WRITE.match(t):
        return mk("write_text_file", path=_p(m, 0, 3), content=m.group(4).strip())
    if m := _REPLACE.match(t):
        return mk("write_text_file", path=_p(m, 0, 3), content=m.group(4).strip(), overwrite=True)
    if m := _MKDIR.match(t):
        return mk("make_folder", path=_p(m, 0))
    if m := _OPEN.match(t):
        return mk("open_app", name=m.group(1).lower().replace("file explorer", "explorer"))
    if m := _REMEMBER.match(t):
        return mk("remember", text=m.group(1).strip())
    if m := _FORGET.match(t):
        return mk("forget", note_id=int(m.group(1)))
    if m := _RECALL.match(t):
        return mk("recall", query=m.group(1).strip())
    if _STATUS.match(t):
        return mk("system_status")
    if m := _FIND.match(t):
        return mk("find_files", pattern=m.group(1), root=_p(m, 1))
    if m := _LIST.match(t):
        return mk("list_folder", path=_p(m, 0))
    if m := _READ.match(t):
        p = _p(m, 0)
        # "show D:\folder" without a file extension is a folder listing
        if "." not in p.replace("\\", "/").rsplit("/", 1)[-1]:
            return mk("list_folder", path=p)
        return mk("read_text_file", path=p)
    return None


def format_result(tool: str, ok: bool, data: dict, error: str | None) -> str:
    if not ok:
        if tool in ("fetch_page", "open_url") and error and error.startswith("Denied: ") and len(error) > 9:
            return "Denied: " + error[8].lower() + error[9:]
        return f"I couldn't do that. {error}"
    if tool == "list_folder":
        its = data["items"]
        lines = [f"{'[dir] ' if i['dir'] else ''}{i['name']}" for i in its[:25]]
        more = f"\n...and {len(its) - 25} more" if len(its) > 25 else ""
        return f"{data['path']} has {len(its)} items:\n" + "\n".join(lines) + more if its else f"{data['path']} is empty."
    if tool == "read_text_file":
        return data["text"][:2000] + ("\n[truncated]" if data["truncated"] or len(data["text"]) > 2000 else "")
    if tool == "find_files":
        m = data["matches"]
        return ("No matches." if not m else f"Found {len(m)}{' (limit reached)' if data['capped'] else ''}:\n" + "\n".join(m[:20]))
    if tool == "system_status":
        free = ", ".join(f"{k} {v} GB free" for k, v in data["free_gb"].items())
        return f"CPU {data['cpu_percent']:.0f}%, RAM {data['ram_used_gb']}/{data['ram_total_gb']} GB, {free}."
    if tool == "fetch_page":
        head = f"{data['title']}\n{data['url']}\n\n" if data.get("title") else f"{data['url']}\n\n"
        return head + data["text"][:1500] + ("\n[shortened]" if len(data["text"]) > 1500 else "")
    if tool == "read_agenda":
        if not data["events"]:
            return f"Nothing on your calendar for {data['from']}" + (f" to {data['to']}." if data["to"] != data["from"] else ".")
        lines = []
        for e in data["events"]:
            when = e["start"][:10] + (" (all day)" if e["all_day"] else " " + e["start"][11:16])
            lines.append(f"{when}  {e['summary']}" + (" [repeats, not expanded]" if e["unexpanded"] else ""))
        return "\n".join(lines)
    if tool == "list_tasks":
        if not data["tasks"]:
            return "No open tasks."
        return "\n".join(f"[{t['status']}] {t['text']}" + (f" (due {t['due']})" if t["due"] else "") for t in data["tasks"])
    if tool == "add_reminder":
        return f"Reminder {data['id']} set for {data['due'].replace('T', ' ')}: {data['text']}"
    if tool == "list_reminders":
        if not data["reminders"]:
            return "No pending reminders."
        return "\n".join(f"{r['id']}. {r['due'].replace('T', ' ')[:16]}  {r['text']}" for r in data["reminders"])
    if tool == "cancel_reminder":
        return f"Cancelled reminder {data['id']}."
    if tool == "mic_test":
        return data["text"]
    if tool == "open_url":
        return f"Opened {data['url']} in your browser."
    if tool == "write_text_file":
        b = f" (old version backed up to {data['backup']})" if data.get("backup") else ""
        return f"Wrote {data['chars']} characters to {data['path']}{b}."
    if tool == "make_folder":
        return f"Created folder {data['path']}."
    if tool == "open_app":
        return f"Opened {data['app']}."
    if tool == "remember":
        return f"Saved as note {data['id']}."
    if tool == "recall":
        n = data["notes"]
        return "I don't have any notes about that." if not n else "\n".join(f"#{x['id']}: {x['text']}" for x in n)
    if tool == "forget":
        return f"Forgot note {data['id']}."
    return "Done."
