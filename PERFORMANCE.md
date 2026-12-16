# PERFORMANCE (Phase 8, measured 2026-12-16 on this laptop: i7-1185G7, 31.7 GB RAM, no GPU, Windows 11)

Scripts were run once or a few times; numbers vary run to run. Nothing here is a benchmark suite.

| What | Measured | Notes |
|------|----------|-------|
| Python import of entry module | 0.11-0.16 s | |
| Start to main window shown (offscreen) | 1.75-2.44 s (3 runs) | All tools, stores, reminder thread, GUI built; voice models are lazy (not loaded). Real display may differ. |
| App memory at ready | 122 MB RSS, 13 threads | before any voice or chat |
| Chat reply, llama3.2:3b via Ollama | first 1.0 s; warm median 1.4 s, max 2.7 s | short answers (<=80 tokens). Ollama tray app 427 MB + server process; the model runner's own RAM was not captured separately. |
| Text commands (parse + policy + tool) | parse 8-9 microseconds; whole command path in tests: milliseconds | |
| TTS (Piper en) | load + first 0.93 s (+125 MB); warm 0.26 s for 4.3 s of audio (0.06x realtime) | |
| STT (faster-whisper small, int8, 4 threads) | load + first 4.3 s (+450 MB, 606 MB total); warm 2.7-3.8 s for 4.1-4.3 s of speech (about 0.65-0.9x realtime) | The slowest part of a voice round trip. |
| STT threads | 2: 4.8 s, 4: 2.7 s, 6: 2.9 s, 8: 3.1 s | 4 (current) is best; no change made. |
| Worst-case parser time on 8000-char junk | 3.5 ms after fix (654 ms before) | |

Voice round trip estimate (sum of measured parts, not measured end to end): speech 4 s + STT ~3 s + chat ~1.5 s + TTS ~0.3 s = about 5 s after you stop talking. Not measured with the real microphone and speakers.

Options if STT feels slow (not applied; each has a quality cost): smaller model (`base`), shorter max recording, or a GPU. Cost of each not measured.
