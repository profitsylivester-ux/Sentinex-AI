# NEXT_STEP

**Phases 1-4 done. 158 tests pass. Local chat (llama3.2:3b, ~16 tok/s) and read-only tools work end to end (headless smoke test).**

1. HAND TESTS (only you can do these): start the app (`D:\Sentinex\.venv\Scripts\python.exe D:\Sentinex\sentinex.py`); type `list files in D:\Sentinex`, then a free question; click Enable Listening, Talk, speak; check the spoken reply; close the window normally.
2. Phase 5 (memory, SQLite on D:, no secrets stored): write PHASE5_PLAN.md first, then build with tests.
3. Later: write/launch tools (tier 2-3, with confirmations), wake word (D-018), Swahili quality (D-015, D-022), cloud providers (needs your keys).
4. Routine work goes to the `sentinex-routine` agent.

**Prompt for a new session:**
> Read PROJECT_STATUS.md and NEXT_STEP.md in D:\Sentinex, then continue from NEXT_STEP.md. Work autonomously, verify tests yourself, ask only when blocked, and report what is done and not done at any problem.
