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
| D-014 | 2026-12-16 | STT: faster-whisper (MIT, SYSTRAN/faster-whisper), int8 on CPU, lazy-loaded behind a `Transcriber` interface | VERIFIED (licence) / PROPOSED (model size) | github.com/SYSTRAN/faster-whisper. README small-model CPU int8 benchmark ~1m42s, 1477 MB RAM (its test audio; not measured here). Start with `small`, benchmark `base` vs `small` in Task 2.4 on this PC |
| D-015 | 2026-12-16 | Swahili STT quality is weak on stock Whisper: ~39.5% WER on FLEURS for large-v3 (ElevenLabs marketing page, vendor-reported). Smaller models will be worse | PROPOSED (unverified, secondary source) | Treat Swahili dictation as best-effort. Fine-tuned Swahili Whisper models exist (e.g. BuzzASR/swahili); evaluate in a later phase. English is the primary STT language |
| D-016 | 2026-12-16 | TTS: Piper (MIT code). English voices from rhasspy/piper-voices. Swahili voice `sw_CD/lanfrica/medium` exists (22,050 Hz, 1 speaker, needs Piper 1.5+) | VERIFIED (exists) | huggingface.co/rhasspy/piper-voices (sw/sw_CD). Piper README: voice licences vary, review each |
| D-017 | 2026-12-16 | Swahili voice licence: repo tag says MIT, but the model card says "See URL"; the lanfrica dataset page says use is permitted for "non-profit, educational, and public benefit purposes" only. OK for personal local use; do NOT redistribute or use commercially | VERIFIED (read dataset page) | lanfrica.com/record/kiswahili-tts-dataset (audio from a Kiswahili Bible recording) |
| D-018 | 2026-12-16 | Input mode: push-to-talk is the default. Wake word deferred to a later task | PROPOSED | openWakeWord code is Apache-2.0, but its pre-trained models are CC-BY-NC-SA-4.0 (non-commercial); custom models trained on ACAV100M inherit that. Personal use is fine, but this blocks any future product use. github.com/dscripka/openWakeWord, huggingface.co/davidscripka/openwakeword |
| D-019 | 2026-12-16 | VAD: Silero VAD (MIT) | VERIFIED (licence) | github.com/snakers4/silero-vad/LICENSE. Not yet checked: whether it can run without torch (ONNX route) to avoid a large dependency; check in Task 2.3 |
| D-020 | 2026-12-16 | Voice models downloaded to D:\Sentinex\models\ (stt\faster-whisper-small, tts\ en_US-lessac-medium + sw_CD-lanfrica-medium, vad\silero_vad.onnx) via tools\fetch_models.py | VERIFIED | model.bin, both .onnx voices: SHA-256 matched Hugging Face's published LFS hash; Silero matched its git blob SHA-1; small JSON/text files size-checked only. All computed SHA-256 in models\voice_hashes.json (git-ignored with models\) |
| D-021 | 2026-12-16 | Local chat model candidates for this CPU-only PC (i7-1185G7, 31.7 GB RAM, no NVIDIA GPU): qwen3.5:4b (3.3 GB), llama3.2:3b (2.0 GB), phi4-mini 3.8b (2.5 GB). gemma4 has no 3-4B tag (e4b is 6.6 GB). Recommendation: pull llama3.2:3b first (smallest, fastest), benchmark qwen3.5:4b against it | PROPOSED (not verified) | ollama.com/library pages: none states a licence on the page; none lists Swahili (llama3.2 lists 8 official languages without it; qwen3.5 claims "201 languages", no list). Speed figures found online (about 9-19 tok/s on other CPUs) came from low-quality sources, so unverified. Licence terms must be read from each model's own licence file before use. Swahili chat quality is unknown, so English is the primary language |
