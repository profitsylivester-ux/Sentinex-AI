# PHASE 3 PLAN: assistant brain (ai/ and core/ orchestrator)

Status: PLAN ONLY. No code, no model pulls. Written 2026-12-16.
Source: ARCHITECTURE.md §3 (lifecycle) and §4 (ai/ contract). Principle: the LLM proposes, deterministic code decides.

## Hardware facts (measured 2026-12-16)
i7-1185G7 (4 cores), 31.7 GB RAM, Intel Iris Xe only (no NVIDIA GPU). Ollama 0.40.19 installed, no models, OLLAMA_MODELS unset. CPU-only inference: expect small models (1-4B, or 7-8B Q4 at a few tokens/s).

## Constraints
- Models only under D:\Sentinex\models\ (D-002). Set OLLAMA_MODELS=D:\Sentinex\models\ollama (D-004) and restart Ollama BEFORE any pull. This is a persistent user-level setting; do it at Task 3.1, say so in the report.
- Local first. `private=True` requests never leave the PC. No cloud provider in Phase 3 (needs your keys and approval; Phase 3.x later).
- LLM output is never an authorization. Tools do not exist yet, so Phase 3 replies are conversation only; actions arrive with tools in Phase 4.
- Every tests-without-a-model rule from Phase 2 applies: fakes for tests, one real-model test skipped if the model is absent.

## Tasks
| # | Task | Test |
|---|------|------|
| 3.0 | Research and record (DECISIONS.md, VERIFIED with sources): which small chat model(s) for this CPU (licence, size, tokens/s, Swahili ability), Ollama API surface. No pulls. | Doc check |
| 3.1 | Set OLLAMA_MODELS to D:, restart Ollama, pull ONE approved model (SHA/size recorded). | `ollama list` shows it; file lives on D: |
| 3.2 | `ai/provider.py`: `Provider` interface, `Completion`, `FakeProvider`. | Unit tests |
| 3.3 | `ai/ollama.py`: HTTP client to localhost:11434 (stdlib or httpx2, already installed), timeouts, streaming, availability check. | Fake server test; one real-model test, skipped if absent |
| 3.4 | `ai/router.py` + `TaskProfile`: local-only now; refuses non-local when private. | Unit tests |
| 3.5 | `ai/tokens.py`: TokenTracker to SQLite on D:, summary to TOKEN_USAGE.md. | Unit tests |
| 3.6 | `core/orchestrator.py`: subscribe to `request.received`, build prompt (short system prompt, language en/sw, recent turns), call router, publish `reply.ready`. Conversation only. E-stop and pause respected. | Tests with FakeProvider: reply published, e-stop stops, pause waits |
| 3.7 | Wire GUI: typed and voice requests get real replies; voice replies spoken via VoiceService.speak; replace the fixed "I heard you" text. | GUI offscreen tests |
| 3.8 | Phase 3 sign-off in TEST_RESULTS.md. | Full suite passes |

## Done criteria
- Typed and spoken questions get a local model reply, spoken when the request came from voice.
- E-stop cancels an in-flight reply and silences speech (automated).
- Nothing is sent off the PC (no network calls except localhost; test asserts the client only targets 127.0.0.1).

## Open decisions for you
1. Which model after 3.0 research (I will recommend one, probably a 3-4B instruct model for speed).
2. Whether to allow cloud providers later (needs API keys; out of Phase 3 scope).
