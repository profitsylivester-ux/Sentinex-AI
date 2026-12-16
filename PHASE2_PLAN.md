# PHASE2_PLAN — Voice (voice/)

Status: PLAN ONLY. No models downloaded, no code written. Written 2026-12-16.
Source: ARCHITECTURE.md §4 (voice/ contract) and §3 (lifecycle). Model choices are open until Task 2.0 verifies them.

## Goal
Local-first voice: wake word or push-to-talk, speech-to-text, and spoken replies. Everything runs on the PC. Audio and transcripts never leave the machine by default (transcript retention is OFF, per settings).

## Contract to implement (ARCHITECTURE §4)
`VoiceService.start_listening() / stop_listening() / speak(text, lang) / barge_in()`
Publishes `voice.state` with values `OFF, IDLE, WAKE, LISTENING, THINKING, SPEAKING` and `request.received` with origin `voice`.

## Constraints from settings and decisions
- Microphone OFF at start; `auto_enable_mic` is False by default (locked).
- Spoken output stays muted until listening is first enabled (`speak_greeting` logic in settings).
- Models only under D:\Sentinex\models\ (D-002). Pip and temp on D: (D-009, D-013).
- Downloads are slow here: fetch with curl to data\wheels or models\, verify SHA-256 against the source, install offline.
- Swahili support is a stated requirement (settings `language` includes "sw"); its TTS voice is still pending (DECISIONS.md).

## Tasks
Each task has a test that runs without a microphone or speaker. Hardware checks are a separate manual step, marked MANUAL.

| Task | What | Test without mic |
|------|------|------------------|
| 2.0 | Verify candidate models: STT (faster-whisper size vs. CPU speed, Swahili accuracy), TTS (Piper voices, Swahili availability), wake-word engine and licence. Record in DECISIONS.md as VERIFIED with sources. | Documented sources; no code |
| 2.1 | `voice/state.py`: state machine for the six states, legal transitions only, publishes `voice.state` on each change. | Unit tests on every legal and illegal transition |
| 2.2 | `voice/audio_io.py` behind a fake: abstract input/output so tests feed WAV files. Real sounddevice backend added last. | Tests use WAV fixtures and a fake device |
| 2.3 | `voice/vad.py`: voice-activity detection on frames. | Tests on synthetic and recorded WAV clips |
| 2.4 | `voice/stt.py`: transcription behind a `Transcriber` interface; faster-whisper backend loaded lazily. | Tests with a fake transcriber; one test with the real model on a short WAV if the model is present, otherwise skipped with reason |
| 2.5 | `voice/tts.py`: `speak(text, lang)` behind a `Speaker` interface; Piper backend. Output muted until listening was first enabled. | Tests with a fake speaker: mute rule, language routing |
| 2.6 | `voice/service.py`: `VoiceService` wiring 2.1–2.5. Transcript becomes `UserRequest(origin=VOICE)` on the bus. `barge_in()` stops TTS. E-stop mutes TTS and closes the mic (ARCHITECTURE §4). | Tests: e-stop mutes and closes; barge-in stops speech; transcript publishes request |
| 2.7 | Wake word or push-to-talk (decide in 2.0). | Tests on a fake detector. MANUAL: real wake word |
| 2.8 | GUI: enable Listening button (currently disabled) and voice state pill. | GUI offscreen tests |
| 2.9 | Phase 2 sign-off checklist in TEST_RESULTS.md, same format as Phase 1. | Full suite passes |

## Done criteria for Phase 2
- All automated tests pass; count recorded in TEST_RESULTS.md.
- E-stop provably silences TTS and closes the mic (automated).
- No audio or transcript written to disk unless retention is ON.
- MANUAL items listed in TEST_RESULTS.md as not run, with reason.

## Open decisions (ask only if blocked)
- STT model size: decided in 2.0 from measured CPU speed on this PC.
- Wake word vs. push-to-talk first: default is push-to-talk, since it is simpler and avoids always-on listening.
- Swahili TTS: if no suitable Piper voice exists, Phase 2 ships English TTS and Swahili is logged as a gap.
