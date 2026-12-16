# PHASE 9 PLAN: packaging and startup

Written 2026-12-17. Rules: commit/push only through `./ship.sh` (full suite first). All earlier safety rules stay. Remote server (7d) stays OFF. No cloud provider.

| # | Task | Output | How it is checked |
|---|------|--------|-------------------|
| 1 | One-command launcher | `start_sentinex.ps1` (+ `-Check`), `make_shortcut.ps1` -> Desktop "Sentinex" | Run `-Check` for real; failure path tested in a folder without a venv; script parse + safety tests |
| 2 | Optional autostart (OFF) | `enable_autostart.ps1`, `disable_autostart.ps1`: one visible shortcut in the current user's Startup folder. No admin, no registry, no scheduled task | Real enable then disable on this PC; static test forbids registry/schtasks/RunAs. Mic and speech start off (app never calls start_listening at launch; test) |
| 3 | Backup / restore of data | `tools/backup.py`, `backup_data.ps1`, `restore_data.ps1` -> `data\snapshots\*.zip` with SHA-256 manifest | Restore round-trip tests: dry run, apply, old files kept as `*.before-restore-*`, tampered/traversal archives refused, secrets (remote.json) never included |
| 4 | Clean-install check | `requirements.txt` (exact pins), `requirements.lock.txt` (full freeze), `clean_install_check.ps1` (throw-away venv + full tests), `tools/verify_models.py` (SHA-256 of voice/STT/VAD files and the Ollama blobs), `SETUP_NEW_PC.md` | Script run for real; verify_models run for real |
| 5 | Docs | `README.md`, `USER_GUIDE.md` | Commands in the guide are the ones in `core/chat_guard.HELP` |
| 6 | Release checklist | `TEST_RESULTS.md` section "Release checklist (Phase 9)" with PASS/FAIL per item + hand-only list | |

Design notes
- Nothing deletes automatically: restore renames, the clean-install script refuses to reuse an existing folder, autostart removal deletes only its own shortcut when you run it.
- Launcher only starts Ollama (`ollama serve`, minimised, `OLLAMA_MODELS` = your user setting) and the app. It downloads nothing.
- Autostart uses `-WindowStyle Hidden` for the PowerShell helper only (no console flash); the shortcut itself is visible in the Startup folder and in Task Manager > Startup.
- Finding while building: Ollama on this PC stores its models on C: (6.2 GB under `C:\Users\Faida\.ollama\models`) although `OLLAMA_MODELS` (user) points to D: and `D:\Sentinex\models\ollama` is empty. The launcher warns; the fix is in SETUP_NEW_PC.md. Nothing was moved.
