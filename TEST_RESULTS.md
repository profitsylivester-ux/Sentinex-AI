# TEST_RESULTS

| Date | Task | Test | Result | Notes |
|------|------|------|--------|-------|
| 2026-12-16 | 1.1 | Locked Python version | PASS | 3.11.9 (agent-run) |
| 2026-12-16 | 1.1 | `ollama list` | PASS | No models installed |
| 2026-12-16 | 1.1 | Venv and folders | PASS | venv 3.11.9 at D:\Sentinex\.venv\Scripts\python.exe; 9 folders + .venv present |
| 2026-12-16 | 1.2 | git init + push to GitHub | PASS | main pushed to origin, commit tracked |
| 2026-12-16 | 1.4 | tests/test_core.py (types, bus) | PASS | 4 tests; frozen/strict models, error isolation |
| 2026-12-16 | 1.5 | tests/test_path_guard.py | PASS | 30 tests: allow/confirm/deny matrix, traversal, UNC, \\?\Volume, GLOBALROOT, ADS, reserved names, secret stores, live GPT detection (EFI+2×Recovery GUIDs found; C/D not blocked) |
