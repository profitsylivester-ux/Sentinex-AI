# NEXT_STEP

**Phase 2 (voice) built and tested: 125 tests pass. See TEST_RESULTS.md "Phase 2 sign-off".**

1. YOU: hand-test voice. Run `D:\Sentinex\.venv\Scripts\python.exe D:\Sentinex\sentinex.py`, click Enable Listening, click Talk, speak one sentence. Expect your words in the chat. Report any mic/speaker problem.
2. Then Phase 3 plan (assistant brain, Ollama): first set OLLAMA_MODELS=D:\Sentinex\models\ollama (D-004). Write PHASE3_PLAN.md before any code.
3. Optional follow-ups: measure whisper-small speed on this PC; test that no audio is written to disk; wake word (D-018); Swahili STT quality (D-015).
4. Routine work (pytest, status docs) goes to the `sentinex-routine` agent.

**Prompt for a new session:**
> Read PROJECT_STATUS.md and NEXT_STEP.md in D:\Sentinex, then continue from NEXT_STEP.md. Work autonomously, verify tests yourself, ask only when blocked, and report what is done and not done at any problem.
