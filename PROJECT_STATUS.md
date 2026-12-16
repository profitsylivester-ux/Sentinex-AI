# PROJECT_STATUS

**Current phase:** 1 — Foundation and GUI
**Current task:** 1.9 — Dashboard (code written, NOT yet tested). PySide6 install in progress.
**Last verified commit:** 7ca09a5 (Tasks 1.6–1.8) on github.com/profitsylivester-ux/Sentinex-AI (main)

## Completed and verified (pushed)
- 1.1 Project skeleton on D:, venv on Python 3.11.9, checkpoint files
- 1.2 ARCHITECTURE.md v1, .gitignore, git init, pushed
- 1.3 GUI research: PySide6 chosen (RESEARCH R-5a, D-008); pip cache and temp redirected to D: (D-009, D-013)
- 1.4 core/types.py (frozen Pydantic contracts), core/bus.py (event bus) — tests pass
- 1.5 security/path_guard.py + partitions.py (fail-closed, EFI/MSR/Recovery blocked) + config/folders.yaml — 30 tests pass
- 1.6 security/audit.py (hash-chained log, redaction), security/estop.py (e-stop, pause) — tests pass
- 1.7 monitoring/system_monitor.py (CPU/RAM/C:/D:/Ollama) — live test passes
- 1.8 monitoring/storage_scan.py (read-only, junction-safe, cancellable) — tests pass; live baseline run done (report in data\exports)

Test count at last commit: 43 passing (before settings tests were added).

## Written but NOT committed and NOT tested
- core/settings.py, core/app_context.py, security/confirmations.py
- interface/ (theme, bridge, visualizer, settings_dialog, main_window)
- sentinex.py (entry point), tests/test_gui.py
- tests/test_core.py: settings tests appended (uncommitted)

These need PySide6 to run. They are not claimed as working.

## In progress
- PySide6-Essentials 6.12.1 wheel: downloaded to D:\Sentinex\data\wheels, SHA-256 verified against PyPI (match).
- pip install from that wheel started in background; it had not finished at handoff. Check: `D:\Sentinex\.venv\Scripts\python.exe -c "import PySide6; print(PySide6.__version__)"`

## Known problems
- pytest-qt is installed but PySide6 is not yet, so `pytest` fails at startup with "No module named 'PySide6'". Fix: finish the PySide6 install, or uninstall pytest-qt until needed.
- Ollama has no models; OLLAMA_MODELS is unset, so pulls would go to C:. Fix in Phase 3 (set to D:\Sentinex\models\ollama first).
- GitHub CLI not logged in. Git push works through Git Credential Manager.
- Slow network to PyPI (~50 KB/s on the default pip route). Large wheels should be fetched with curl to D:\Sentinex\data\wheels and installed with --find-links.
- Storage finding: C:\Users\Faida has a 14 GB .git at profile root and 32.6 GB VirtualBox VMs. Recommendations only; nothing changed.

## Autonomy rule (from user)
Keep going on tasks without waiting for approval. Ask only when blocked. When blocked, write a report of what is done and what is not.
