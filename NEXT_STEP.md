# NEXT_STEP

**Phases 1-4 done. 158 tests pass. Local chat (llama3.2:3b, ~16 tok/s) and read-only tools work end to end (headless smoke test).**

0. Phase 5 (memory) done: try `remember that my dog is called Biscuit`, then `what do you remember about dog`, then `forget note 1` (asks for approval).
1. HAND TESTS (done by user for phases 2-4): start the app (`D:\Sentinex\.venv\Scripts\python.exe D:\Sentinex\sentinex.py`); type `list files in D:\Sentinex`, then a free question; click Enable Listening, Talk, speak; check the spoken reply; close the window normally.
2. Phase 6 done (write/launch tools). Try: `create folder D:\Sentinex\data\play`, `create file D:\Sentinex\data\play\a.txt with hello`, `replace file D:\Sentinex\data\play\a.txt with bye` (asks approval, backs up), `open notepad`.
3. Next: Phase 7 plan (browser/productivity/remote/attention) - choose scope; each needs its own plan and approvals.
3. Later: write/launch tools (tier 2-3, with confirmations), wake word (D-018), Swahili quality (D-015, D-022), cloud providers (needs your keys).
4. Routine work goes to the `sentinex-routine` agent.

**Prompt for a new session:**
> Read PROJECT_STATUS.md and NEXT_STEP.md in D:\Sentinex, then continue from NEXT_STEP.md. Work autonomously, verify tests yourself, ask only when blocked, and report what is done and not done at any problem.

**Phase 7a (read-only browser) done.** Manual checks: PHASE7A_PLAN.md bottom. Next: 7b Productivity (read-only first): needs its own plan; any Google/Microsoft account access needs a login only the user can create.

**Phase 7b (read-only agenda/tasks from local files) done.** Checks: PHASE7B_PLAN.md. Next: 7c Attention (plan first). Cloud calendar/mail needs your own account login: not started.

**Phase 7c (local reminders) done.** Checks: PHASE7C_PLAN.md. Next: 7d Remote (plan first; needs your decision on channel and any account/token only you can create).

**Phase 7 (a-d) complete.** Live checks pending for 7a-7d (see each PHASE7*_PLAN.md). Remote is OFF by default. Later: Google/Microsoft calendar/mail (needs your login/keys), phone push (needs your account/token), wake word (D-018), Swahili quality, cloud providers (keys).

**Phase 8 done.** Read SECURITY_AUDIT.md, PERFORMANCE.md, MANUAL_CHECKS.md. Waiting for the user to say go for Phase 9 (packaging/startup). Rule: use ./ship.sh "msg" (runs full suite, commits and pushes only if it passes).

**Phase 9 done.** Do the "only you can verify" list at the bottom of TEST_RESULTS.md (Release checklist). Then: move Ollama models to D: (SETUP_NEW_PC.md), decide on English-only whisper models (base.en 145 MB / small.en 484 MB / medium.en 1.5 GB, not downloaded). Remote (7d) stays off; no cloud provider.

**small.en in use (D-024).** Try your real voice: `my tasks`, `agenda tomorrow`, `status`. To switch back, set `"stt_model_en": "faster-whisper-small"` in data\settings.json. D-004 resolved (Ollama on D:). Hand items remain in TEST_RESULTS.md.
