# PHASE 7b PLAN: read-only productivity (local files only)

Written 2026-12-16. Goal: Sentinex reads your agenda and to-do list. Read-only, no accounts, no cloud: it reads a local `.ics` calendar file and a local markdown task file. Google/Microsoft access is NOT part of 7b (it needs a login only the user can create; deferred, listed in NEXT_STEP).

| # | Task | Test |
|---|------|------|
| 7b.1 | `productivity/ics.py`: stdlib .ics parser (VEVENT: SUMMARY, DTSTART/DTEND date or datetime, line folding, escapes, simple RRULE DAILY/WEEKLY/MONTHLY/YEARLY with COUNT/UNTIL/INTERVAL). Events between two dates. | Parser tests |
| 7b.2 | `productivity/tasks.py`: markdown checklist parser (`- [ ] text due:YYYY-MM-DD`), open/overdue/due soon. | Parser tests |
| 7b.3 | `config/productivity.yaml` default paths; tools `read_agenda` and `list_tasks` (tier 1, path through PathGuard, size cap, injected clock). | Policy + executor tests |
| 7b.4 | Intents: `what's on my agenda [today/tomorrow/this week]`, `my tasks`. Output is plain formatted text, never passed to the model as instructions. | Intent tests |
| 7b.5 | Wire, manual check list, sign-off. | Full suite |

Limits: no editing of calendar or tasks (write support would be a later, confirmed step). RRULE support is partial (no BYDAY lists, no EXDATE); unsupported rules are shown once and flagged "repeats (not expanded)".

## Manual live-check list
1. Export or save any `.ics` file to `D:\Sentinex\data\calendar.ics` (e.g. download your calendar from Google/Outlook yourself); create `D:\Sentinex\data\tasks.md` with lines like `- [ ] Call Ann due:2026-12-20`.
2. Run the app; type `what's on my agenda`, `agenda tomorrow`, `show my calendar this week`, `show my tasks`.
3. Confirm recurring events appear; ones with BYDAY rules show "[repeats, not expanded]".
4. Point `calendar_file` at `C:\Users\Faida\.ssh\x.ics` in config/productivity.yaml: must be refused.

## Status: 7b.1-7b.5 done. 275 tests pass. Not built: editing tasks/events, Google/Microsoft accounts (needs a login only the user can create).
