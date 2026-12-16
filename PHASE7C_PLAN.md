# PHASE 7c PLAN: attention (local reminders)

Written 2026-12-16. Goal: Sentinex can remind you of things at a time you set, on screen and by voice. Notification only: a reminder never runs an action, never contacts the internet, and its text is shown as plain text. No push to phone (that is 7d).

| # | Task | Test |
|---|------|------|
| 7c.1 | `attention/when.py`: parse `in N minutes/hours/days`, `at HH[:MM][am/pm]`, `tomorrow at ...`; deterministic, injected clock; past times and >1 year rejected. | Table tests |
| 7c.2 | `attention/store.py`: SQLite ReminderStore (add, list pending, due, mark fired, cancel); secret-looking text refused (same rule as memory); caps (200 pending, 300 chars). | Store tests |
| 7c.3 | `attention/service.py`: `tick(now)` fires due reminders as a normal reply (shown + spoken). Does not fire while e-stop or pause is active (stays pending, fires after resume). Fires each once; missed ones after restart are shown as "missed". Background thread, stoppable. | Fake-clock tests |
| 7c.4 | Tools `add_reminder` (tier 2), `list_reminders` (tier 1), `cancel_reminder` (tier 3, confirm). Intents: `remind me to X in 10 minutes`, `remind me at 14:30 to X`, `my reminders`, `cancel reminder 3`. | Policy/intent tests |
| 7c.5 | Wire in sentinex.py, manual checks, sign-off. | Full suite |

Not built: recurring reminders, snooze, proactive nudges from tasks/calendar (could come later as notice-only).

## Manual live-check list
1. Run the app; type `remind me to stretch in 1 minute`; wait: a "Reminder: stretch" message appears (and is spoken if voice is on).
2. `my reminders` lists it before it fires; `cancel reminder N` asks for approval in the Permissions tab.
3. `remind me to x sometime` -> honest "could not understand that time".
4. Set a reminder, press E-stop before it is due, reset: it fires after resume (as "Missed reminder" if >10 min late).
5. Close and reopen the app with a pending reminder: it persists (data\reminders.db).

## Status: 7c.1-7c.5 done. 303 tests pass. Not built: recurring, snooze, proactive nudges.
