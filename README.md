# Sentinex

A private personal assistant that runs on your own PC. Chat uses a local model (Ollama, llama3.2:3b); speech uses local models (Whisper, Piper). No cloud service is used, and no account is needed.

**Start:** double-click the **Sentinex** desktop shortcut (create it once with `.\make_shortcut.ps1`), or run `.\start_sentinex.ps1`. It checks Python, models and Ollama, starts Ollama if needed, and tells you plainly if something is missing.
**Stop:** close the window (or press the red emergency-stop button first if something is running).
**Update:** `git pull`, then `.\clean_install_check.ps1` (must say PASS), then restart. Back up first: `.\backup_data.ps1`.

More: `USER_GUIDE.md` (what to say or type), `SETUP_NEW_PC.md` (new computer), `SECURITY_AUDIT.md`, `MANUAL_CHECKS.md`, `TEST_RESULTS.md`.
