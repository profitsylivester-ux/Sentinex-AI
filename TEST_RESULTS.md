# TEST_RESULTS

| Date | Task | Test | Result | Notes |
|------|------|------|--------|-------|
| 2026-12-16 | 1.1 | Locked Python version | PASS | 3.11.9 (agent-run) |
| 2026-12-16 | 1.1 | `ollama list` | PASS | No models installed |
| 2026-12-16 | 1.1 | Venv and folders | PASS | venv 3.11.9 at D:\Sentinex\.venv\Scripts\python.exe; 9 folders + .venv present |
| 2026-12-16 | 1.2 | git init + push to GitHub | PASS | main pushed to origin, commit tracked |
| 2026-12-16 | 1.4 | tests/test_core.py (types, bus) | PASS | 4 tests; frozen/strict models, error isolation |
| 2026-12-16 | 1.5 | tests/test_path_guard.py | PASS | 30 tests: allow/confirm/deny matrix, traversal, UNC, \\?\Volume, GLOBALROOT, ADS, reserved names, secret stores, live GPT detection (EFI+2×Recovery GUIDs found; C/D not blocked) |
| 2026-12-16 | 1.6 | tests/test_security_monitor.py | PASS | audit hash chain + tamper detection, secret redaction, e-stop stops worker and wakes paused worker, pause/resume, live snapshot (C:, D:) |
| 2026-12-16 | 1.8 | tests/test_storage_scan.py | PASS | read-only (tree unchanged), junction skipped, denied roots refused (C:\Windows, \\?\Volume{recovery}), cancel |
| 2026-12-16 | 1.8 | Live baseline scan | PASS | D:\ 3.29 GB/4,415 files 0.4 s; C:\Users\Faida 216.98 GB/1,727,977 files 92.8 s, 7 secret-store dirs denied, 3,703 links skipped, 6 read errors; report in data\exports |
| 2026-12-16 | 1.9 | PySide6 import | PASS | PySide6 6.12.1 installed offline from data\wheels (PySide6-Essentials + shiboken6, both SHA-256 verified against PyPI) |
| 2026-12-16 | 1.9 | tests/test_gui.py (offscreen) | PASS | 9 GUI tests incl. e-stop, pause, approval round-trip, deny-on-estop, audit chain. First run exposed a shutdown race (late snapshot timer hit a closed thread pool); fixed with a closing guard in main_window.py |
| 2026-12-16 | 1.4 | settings tests (test_core.py) | PASS | Included in full run |
| 2026-12-16 | 1.9 | Full suite `pytest -q` | PASS | 53 passed at commit 2473360 |
| 2026-12-16 | 1.9 | `python sentinex.py` smoke | PASS (partial) | Window stayed up 12 s, empty stderr. Killed by the agent: CloseMainWindow did not close it, so graceful close from the UI is not verified by hand |
| 2026-12-16 | 1.10 | Storage tab: loader + GUI tests | PASS | test_load_latest_report_round_trip, test_load_latest_report_survives_corrupt_file, test_storage_tab_empty_then_shows_saved_report |
| 2026-12-16 | 1.10 | Full suite `pytest -q` | PASS | 56 passed |
| 2026-12-16 | 1.10 | Storage tab reads live report | PASS | Loads storage_baseline_20261216_165841.json: D:\ 3.29 GB / 4,415 files; C:\Users\Faida 216.98 GB / 1,727,977 files |

## Phase 1 sign-off checklist

Automated = covered by pytest. Manual = checked by running the app or a live command.

| # | Requirement | Evidence | Status |
|---|-------------|----------|--------|
| 1 | Python 3.11.9 venv on D: | 1.1 rows | PASS (automated check and manual) |
| 2 | Event bus and typed contracts | test_core.py (frozen/strict models, error isolation) | PASS (automated) |
| 3 | PathGuard fail-closed; blocked partitions (EFI, MSR, Recovery) denied | test_path_guard.py, 30 tests incl. live GPT detection | PASS (automated + live) |
| 4 | Audit log is hash-chained; tamper detected; secrets redacted | test_security_monitor.py, test_gui.py audit check | PASS (automated) |
| 5 | Emergency stop and pause stop work and reach workers | test_security_monitor.py, test_gui.py estop/pause | PASS (automated) |
| 6 | Pending approvals deny on e-stop; timeout denies | test_gui.py test_estop_denies_pending_approval | PASS (automated); timeout path covered by broker design, not separately tested |
| 7 | System monitor live (CPU, RAM, C:, D:, Ollama) | live test in test_security_monitor.py; dashboard bars | PASS (automated + manual) |
| 8 | Storage scan read-only, junction-safe, cancellable, denied roots refused | test_storage_scan.py; live baseline run | PASS (automated + live) |
| 9 | Dashboard opens and shows status, approvals, e-stop, storage | test_gui.py; app launched | PASS (automated); manual click-through not done |
| 10 | Settings saved safely, bad file kept aside | test_core.py settings tests | PASS (automated) |
| 11 | Storage Intelligence panel reads the latest report, display only | test_gui.py storage tab; live report load | PASS |
| 12 | Work committed and pushed | 1.9 in 2473360; 1.10 in the commit that adds this checklist (`git log -1`) | PASS |

## Not done in Phase 1 (carry-over)
- D-004: OLLAMA_MODELS still unset. Planned for Phase 3, before any model pull.
- Graceful close of the dashboard from its window has not been checked by hand. The close handler is exercised by the test fixture.
- Storage findings from PROJECT_STATUS (14 GB .git at profile root, 32.6 GB VirtualBox VMs) are recommendations only. Nothing was changed.
- pytest-qt is in requirements; it now runs with PySide6 installed.

## Phase 2 (voice) sign-off, 2026-12-16
Suite: **125 passed**. Real-model tests run on this PC; they skip with a reason if a model file is missing.

| # | Item | Evidence | Result |
|---|------|----------|--------|
| 1 | Voice state machine, legal transitions only | test_voice_state.py (40) | PASS |
| 2 | Audio I/O behind fakes, WAV input | test_audio_io.py | PASS |
| 3 | Silero VAD + endpointer (real model on Piper-synthesised speech) | test_voice_models.py | PASS |
| 4 | faster-whisper small transcribes synthesised English (real model, CPU int8) | test_voice_models.py | PASS |
| 5 | Piper English and Swahili voices produce audio; language routing | test_voice_models.py | PASS |
| 6 | Speech muted until listening first enabled | test_voice_service.py | PASS |
| 7 | E-stop closes mic, mutes speech, state OFF; nothing starts until reset | test_voice_service.py | PASS |
| 8 | Barge-in stops speech and listens | test_voice_service.py | PASS |
| 9 | Push-to-talk transcript becomes UserRequest(origin=voice) | test_voice_service.py, test_gui.py | PASS |
| 10 | GUI: Enable Listening, Talk, pills, e-stop reflected | test_gui.py (offscreen, fake service) | PASS |
| 11 | No audio or transcript written to disk | code review only: nothing in voice/ writes files; no test asserts it | NOT TESTED |

## Not done in Phase 2
- **Hand test with a real microphone and speakers has not been done** (voice/devices.py: MicSource, SpeakerSink). sounddevice sees 37 devices; no audio was captured or played here.
- Wake word: deferred (D-018). Push-to-talk only.
- Swahili speech recognition is weak (D-015). Swahili TTS is untested by ear; test only checks audio is produced.
- Replies are not spoken yet: there is no assistant brain until Phase 3, so the GUI answers a voice request with a fixed "I heard you" message.
- Speed of faster-whisper small on this PC was not measured.

## Phase 3 (brain) status, 2026-12-16: code done, NO real model yet
Suite: **138 passed** (3 consecutive runs). All brain tests use fakes or a local fake HTTP server.

| # | Item | Evidence | Result |
|---|------|----------|--------|
| 3.2 | Provider interface, FakeProvider | test_brain.py | PASS |
| 3.3 | Ollama client (loopback only, errors, availability) | test_brain.py with fake server | PASS (fake); real Ollama NOT TESTED |
| 3.4 | Router: private never uses remote, skips unavailable | test_brain.py | PASS |
| 3.5 | TokenTracker SQLite + summary | test_brain.py | PASS |
| 3.6 | Orchestrator: reply, history, honest failure, e-stop before and during generation | test_brain.py | PASS |
| 3.7 | GUI: typed text gets reply; voice replies spoken | typed path tested; voice-speak path not tested | PARTIAL |
| 3.1 | OLLAMA_MODELS on D:, llama3.2:3b pulled | ollama list; real-model test (16 tok/s) | PASS |

Also: `_submit` now ignores a closed pool (hardening for window close).

Update: real-model test added (skips if model absent). Suite now 139. Swahili chat quality is poor (D-022). App not hand-tested with mic or typed chat in the window.

## Phase 4 (tools and policy) status, 2026-12-16
Suite size: see latest run below. New file: tests/test_actions.py (19 tests).

| # | Item | Evidence | Result |
|---|------|----------|--------|
| 4.1 | Tool base + registry | test_actions.py | PASS |
| 4.2 | PolicyEngine: unknown tool, bad args, PathGuard denies (blocked path, UNC), tier 2/3/4 and remote rules | test_actions.py | PASS |
| 4.3 | Executor: deny, confirm declined (timeout) and approved, e-stop, tool exception, verify flag, audit chain intact | test_actions.py | PASS |
| 4.4 | Tools: list_folder, read_text_file (binary refused), find_files (cap, junction-safe), system_status | test_actions.py | PASS |
| 4.5 | Rule-based intents; free text and "delete everything" are NOT actions; orchestrator runs actions instead of chat, reports denials honestly | test_actions.py | PASS |
| - | Live in the app (typing "list files in D:\Sentinex") | not hand-tested; wired in sentinex.py only | NOT TESTED |
| - | No write, delete, launch or PowerShell tools exist. LLM does not plan actions. | by design | n/a |

## Phase 4 hand test and Phase 5 (memory), 2026-12-16
- Hand test of the real app (typed commands, voice in/out, e-stop, close): user reported "all is well" (not itemised step by step).
- Phase 5 suite: 172 passed. Memory store (SQLite+FTS5, persists across reopen, export), secret refusal (password, API key, card, private key, token), remember/recall/forget tools (forget needs confirmation and is verified), intents, relevant notes added to chat prompt as data. PASS.
- NOT TESTED: memory commands typed in the live window; export has no GUI button.

## Phase 6 (write and launch tools), 2026-12-16
User confirmed the approval-tab fix works in the live app. Suite: 186 passed.
PASS (automated): new file allowed and verified; existing file not overwritten by default; overwrite needs confirmation and makes a backup in data\backups; writes denied for C:\Windows, UNC and .ssh; Sentinex code and C:\Users\Faida writes need confirmation; make_folder; open_app allowlist only, no shell; intents; dangerous phrases (delete, format, powershell, rm) are not actions.
NOT TESTED: the real window with these commands; real launching of Notepad and others (tests use a fake launcher).
Not built by design: delete, PowerShell, arbitrary programs, LLM-planned actions.
