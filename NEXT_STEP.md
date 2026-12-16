# NEXT_STEP

**Phase 1 is complete (tasks 1.1–1.10). Next: plan Phase 2 (voice).**

ARCHITECTURE.md names the Phase 2 module (voice/: VoiceService, voice.state topics, faster-whisper STT, Piper TTS) but has no task list for it. Before any model download:

1. Write a Phase 2 task breakdown in ARCHITECTURE.md or a new PHASE2_PLAN.md, one task per testable step, each with a test that can run without a microphone.
2. Check the chosen STT/TTS models against DECISIONS.md "Pending verification" (STT model, Swahili TTS, wake word). Models go under D:\Sentinex\models\ only.
3. Start Task 2.1 from that plan.

Model downloads are large and slow on this network. Use curl to D:\Sentinex\data\wheels or models\, verify SHA-256 against the source, then install offline.

**Prompt for a new session:**
> Read PROJECT_STATUS.md and NEXT_STEP.md in D:\Sentinex, then continue from NEXT_STEP.md. Work autonomously, verify tests yourself, ask only when blocked, and report what is done and not done at any problem.
