# PROJECT_STATUS

**Current phase:** 1 — Foundation and GUI (Phase 1 checklist recorded in TEST_RESULTS.md)
**Current task:** Phase 2 planning done (PHASE2_PLAN.md). Next: Task 2.0 model verification.
**Last verified commit:** 2473360 (Task 1.9, GUI and settings) + Task 1.10 commit (storage tab), both on github.com/profitsylivester-ux/Sentinex-AI (main)

## Completed and verified (pushed)
- 1.1 Project skeleton on D:, venv on Python 3.11.9, checkpoint files
- 1.2 ARCHITECTURE.md v1, .gitignore, git init, pushed
- 1.3 GUI research: PySide6 chosen (RESEARCH R-5a, D-008); pip cache and temp redirected to D: (D-009, D-013)
- 1.4 core/types.py (frozen Pydantic contracts), core/bus.py (event bus), core/settings.py — tests pass
- 1.5 security/path_guard.py + partitions.py (fail-closed, EFI/MSR/Recovery blocked) + config/folders.yaml — 30 tests pass
- 1.6 security/audit.py (hash-chained log, redaction), security/estop.py (e-stop, pause) — tests pass
- 1.7 monitoring/system_monitor.py (CPU/RAM/C:/D:/Ollama) — live test passes
- 1.8 monitoring/storage_scan.py (read-only, junction-safe, cancellable) — tests pass; live baseline run done
- 1.9 interface/ dashboard, settings dialog, approvals, sentinex.py entry point — 9 offscreen GUI tests pass; app launches; shutdown race fixed
- 1.10 Storage tab (display of latest saved baseline, read-only) + Phase 1 sign-off checklist in TEST_RESULTS.md

Test count: 56 passing (pytest -q), at the time of 1.10.

## Known problems
- Ollama has no models; OLLAMA_MODELS is unset, so pulls would go to C:. Fix in Phase 3 (set to D:\Sentinex\models\ollama first) — D-004.
- Graceful close of the dashboard window by hand not verified (only via tests).
- GitHub CLI not logged in. Git push works through Git Credential Manager.
- Slow network to PyPI. Large wheels: fetch with curl to D:\Sentinex\data\wheels, verify SHA-256, install with --no-index --find-links. Note: pip needs all dependency wheels present (PySide6 needs shiboken6).
- Storage finding: C:\Users\Faida has a 14 GB .git at profile root and 32.6 GB VirtualBox VMs. Recommendations only; nothing changed.

## Token budget`n- Main model for planning and design; routine runs via .claude/agents/sentinex-routine.md (haiku).
- /model, /compact and /clear are user-typed commands; the agent cannot run them.

## Autonomy rule (from user)
Keep going on tasks without waiting for approval. Ask only when blocked. When blocked, write a report of what is done and what is not.


## Task 2.0 status (2026-12-16)
Research recorded in DECISIONS.md D-014..D-019. Nothing downloaded or installed. Open: user approval of model choices; Swahili STT quality is weak (secondary source); Whisper timings are from the README, not measured here.

## Phase 2 status (2026-12-16)
Tasks 2.0-2.9 done in code; 125 tests pass. Models in models\ (D-020). Packages installed offline from data\wheels. Real mic/speaker hand test NOT done. Phase 3 not started.

## Phase 3 status (2026-12-16)
AI layer and orchestrator done against fakes (138 tests). No Ollama model pulled; OLLAMA_MODELS still unset. Awaiting approval for 3.1.

## Phase 4 status (2026-12-16)
PolicyEngine, ToolRegistry, ActionExecutor, 4 read-only tools, rule-based intents done (158 tests). Wired in sentinex.py; smoke-tested headless with the real model. Hand tests of the real window, mic and speakers not done.

## Phase 5 status (2026-12-16)
Memory store, tools, intents, prompt notes done; 172 tests pass; wired in sentinex.py. Phase 6 not planned.

## Phase 6 status (2026-12-16)
Write/launch tools done (186 tests), wired in sentinex.py. Delete, shell and LLM-planned actions deliberately not built.

## Phase 7a status (2026-12-16)
Read-only browser done: UrlGuard allowlist (config/web.yaml), pinned-IP RealFetcher with per-hop checks, HTML-to-text, fetch_page/open_url tools, policy URL check, summarise intent (model has no tools). 255 tests pass offline. Live internet checks not run (list in PHASE7A_PLAN.md). 7b not started.

## Phase 7b status (2026-12-16)
read_agenda (.ics) and list_tasks (markdown) tools, intents, config/productivity.yaml. 275 tests pass. Read-only; no accounts. Live checks not run. 7c not started.

## Phase 7c status (2026-12-16)
Reminders: when-parser, SQLite store, ReminderService (fires as replies; holds during e-stop/pause), add/list/cancel tools, intents; wired in sentinex.py. 303 tests pass. Live checks not run. 7d not started.

## Phase 7d status (2026-12-16)
Remote read-only gateway (token hash, lockout, rate limit, 4-tool allowlist, no LLM), loopback-only server, pair CLI; off by default. 315 tests pass. Phase 7 a-d built; live checks not run.

## Phase 8 status (2026-12-16)
Security audit (SECURITY_AUDIT.md: 7 findings, all fixed), anti-invention chat guard, coverage 90%->91% (security files at 96-100%), PERFORMANCE.md, MANUAL_CHECKS.md. Tests pass (see last ship). Phase 9 NOT started (waiting for the user).

## Phase 9 status (2026-12-17)
Packaging done: start_sentinex.ps1 + make_shortcut.ps1, optional autostart (Startup-folder shortcut, OFF), tools/backup.py + backup/restore scripts, requirements.txt pinned + lock, clean_install_check.ps1 (PASS, 682 tests in a fresh venv), tools/verify_models.py, SETUP_NEW_PC.md, README.md, USER_GUIDE.md, release checklist in TEST_RESULTS.md. Ollama models were on C:; the user moved them to D: (D-004 resolved, checklist item 11 now PASS). Voice/mic work (mic setting, mic test) from the previous session is also in. Remote server stays off; no cloud provider.

## Speech model update (2026-12-17)
small.en downloaded and SHA-256 verified (D-024); used for language "en" via setting stt_model_en, multilingual small kept for "sw"/Swahili-looking text, with fallback. Generated speech 21/21 for both models. Real-voice accuracy not yet verified.
