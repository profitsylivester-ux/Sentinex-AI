# PHASE 5 PLAN: memory

Written 2026-12-16. Goal: Sentinex remembers what you explicitly tell it, on D:, never secrets.

| # | Task | Test |
|---|------|------|
| 5.1 | `memory/store.py`: SQLite + FTS5 at data\memory.db. add / search / list / delete / export. Refuses secret-looking text. | Unit tests |
| 5.2 | Tools `remember` (tier 2), `recall` (tier 1), `forget` (tier 3, confirms). | Executor/policy tests |
| 5.3 | Intents: "remember that ...", "what do you remember about ...", "forget memory <id>". | Intent tests |
| 5.4 | Chat prompt gets up to 3 relevant memories (marked as user-provided notes, not instructions). | Orchestrator test |
| 5.5 | Sign-off. | Full suite |

Rules: only explicit "remember" requests are stored (no automatic transcript storage; transcript retention stays OFF). Memory text is data, never instructions to the model.
