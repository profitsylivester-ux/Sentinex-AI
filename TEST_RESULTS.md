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
| 2026-12-16 | 1.9 | tests/test_gui.py | NOT RUN | PySide6 install pending (wheel verified by SHA-256, pip install in progress) |
| 2026-12-16 | 1.4 | settings tests (test_core.py) | NOT RUN | Added, blocked by pytest-qt needing PySide6 |
