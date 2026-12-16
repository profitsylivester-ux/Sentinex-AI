# DECISIONS

Format: ID | Date | Decision | Status (LOCKED / VERIFIED / PROPOSED) | Evidence / reason

| ID | Date | Decision | Status | Evidence |
|----|------|----------|--------|----------|
| D-001 | 2026-12-16 | Runtime: Python 3.11.9, venv at D:\Sentinex\.venv | LOCKED | `python --version` → 3.11.9 at locked path (verified by agent) |
| D-002 | 2026-12-16 | All Sentinex data, models, logs and venv on D: | LOCKED | Disk facts in brief |
| D-003 | 2026-12-16 | Reuse existing Ollama models first | LOCKED | `ollama list` → empty; nothing to reuse |
| D-004 | 2026-12-16 | Set OLLAMA_MODELS to D:\Sentinex\models\ollama before any pull | PROPOSED (Phase 3) | OLLAMA_MODELS unset; default path is on C: |

Pending verification (later phases): GUI stack (PySide6), STT model, Swahili TTS, wake-word training, cloud providers, Android triage route, BitLocker status.
| D-005 | 2026-12-16 | Single-process, event-driven app; Pydantic contracts; PolicyEngine is the sole action authority | LOCKED | ARCHITECTURE.md v1 |
| D-006 | 2026-12-16 | Blocked partitions identified by GPT type GUID + "no drive letter" rule, enforced in PathGuard | PROPOSED (implement Task 1.x) | ARCHITECTURE.md §4 |
| D-007 | 2026-12-16 | Remote repo: github.com/profitsylivester-ux/Sentinex-AI, branch main; data/ and models/ git-ignored | LOCKED (user request) | User instruction |
| D-008 | 2026-12-16 | GUI: PySide6-Essentials 6.12.1 (LGPL), confirmed over PyQt6, Electron/Tauri, Flet, Dear PyGui | VERIFIED | RESEARCH.md R-5a |
| D-009 | 2026-12-16 | pip cache on D:\Sentinex\data\pip-cache (via .venv\pip.ini) to keep C: writes at zero | LOCKED | C: is tight (~42 GB free) |
| D-010 | 2026-12-16 | PathGuard: only C:/D: drive-letter paths; UNC/device/volume-GUID paths always denied; realpath resolves junctions; fail-closed default DENY | VERIFIED | 30 tests pass |
| D-011 | 2026-12-16 | Reads of non-user, non-system C: paths (e.g. C:\ProgramData) default DENY; browser profiles, Credentials, DPAPI, .ssh always DENY | VERIFIED | config/folders.yaml |
| D-012 | 2026-12-16 | Writes to Sentinex's own code (D:\Sentinex except data\) need confirmation | VERIFIED | test_path_guard |
| D-013 | 2026-12-16 | pip TEMP redirected to D:\Sentinex\data\tmp during installs | LOCKED | Keeps C: writes at zero |
