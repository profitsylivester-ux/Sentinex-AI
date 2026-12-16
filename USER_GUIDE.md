# Sentinex user guide

## Start and stop
- **Start:** Desktop shortcut "Sentinex" (made by `make_shortcut.ps1`) or `start_sentinex.ps1`. If something is missing you get a message box saying what.
- **Start at login (optional, OFF by default):** `.\enable_autostart.ps1` / `.\disable_autostart.ps1`. It only adds or removes one shortcut in your own Startup folder.
- **Microphone and speech are always OFF at start.** Click *Enable Listening* to turn voice on (spoken replies stay muted until then); the microphone only opens while you press *Talk*, which records one phrase.
- **Stop:** close the window. The red **Emergency stop** cancels running work and drops pending replies; reset resumes.
- **Update:** back up (`.\backup_data.ps1`), `git pull`, run `.\clean_install_check.ps1` (needs to end in PASS), restart.

## What you can say or type
Type in the box, or press Talk and speak. Only these phrases make Sentinex do things; anything else is a normal chat answer (which can never act or look at your files).

| Topic | Examples |
|---|---|
| Files (read) | `list files in D:\Sentinex` · `read D:\Sentinex\README.md` · `find notes in D:\Sentinex` |
| Files (write) | `create folder D:\Sentinex\data\play` · `create file D:\Sentinex\data\play\a.txt with hello` · `replace file ... with ...` (asks your approval, keeps a backup) |
| Apps | `open notepad` (a short fixed list of apps) |
| Memory | `remember that my dog is called Biscuit` · `what do you remember about dog` · `forget note 1` (asks approval) |
| Tasks and agenda | `my tasks` · `agenda` · `agenda tomorrow` · `agenda this week` (read from `data\tasks.md` and `data\calendar.ics`) |
| Reminders | `remind me to stretch in 10 minutes` · `remind me to call Sam at 15:30` · `my reminders` · `cancel reminder 2` (asks approval) |
| Web (read only) | `read https://en.wikipedia.org/wiki/Zanzibar` · `summarise https://...` for sites on the list in `config\web.yaml` |
| Computer | `status` (CPU, memory, disk) |
| Microphone | `mic test` (records 3 s, shows level; audio is not kept) |
| Chat | Anything else: questions, advice, small talk. English by default; write in Swahili to get Swahili. |

## Settings (edit data\settings.json while Sentinex is closed; the Settings dialog covers only name, language, voice and the opt-ins)
`user_name`, `language`, `english_voice`, `stt_model_en` (English speech model; set `faster-whisper-small` to go back to the multilingual model), `microphone` (part of a device name; empty = automatic, skips virtual cables), `voice_debug` (OFF: when on, keeps ONLY the last recording in `data\debug`), `chat_model`.

## Backup and restore
- `.\backup_data.ps1` writes a new zip in `data\snapshots\` (memory, reminders, settings, tasks, calendar, config). It never overwrites or deletes.
- `.\restore_data.ps1 -File <zip>` shows what would change; add `-Apply` (with Sentinex closed) to restore. Replaced files are kept as `*.before-restore-<time>`.

## What is stored where
| Where | What |
|---|---|
| `data\settings.json` | your settings |
| `data\memory.db` | notes you asked it to remember |
| `data\reminders.db`, `data\tasks.md`, `data\calendar.ics` | reminders, tasks, agenda |
| `data\logs\audit.jsonl` | tamper-evident record of every action (secrets redacted) |
| `data\logs\sentinex.log` | app log (voice transcripts only when `voice_debug` is on) |
| `data\backups` | copies made before a file is replaced · `data\snapshots`: data backups |
| `models\` | voice, speech and VAD models · Ollama chat model (see SETUP_NEW_PC.md) |

## What Sentinex never does
- Never lets the chat model choose actions; only the fixed phrases above act.
- Never deletes files, runs PowerShell or arbitrary programs, installs software, or changes system settings.
- Never touches the C: system folders, other drives' recovery partitions, key/secret files (`.env`, `.ssh`, `*.pem`...), or network shares.
- Never uses the microphone until you enable it, and never keeps recordings (except the single debug file when you switch `voice_debug` on).
- Never logs in anywhere, submits forms, or downloads files; the browser reads text from allowed https sites only.
- Never sends data to a cloud AI service. The remote-access server exists but is OFF and listens on this PC only.

## What is spoken vs shown
The chat shows the exact result (for example `[open] Buy milk`). Spoken replies use plain sentences ("You have 2 open tasks: Buy milk, and Finish Sentinex tests."), without symbols, and very long results are shortened with "The rest is in the chat."
