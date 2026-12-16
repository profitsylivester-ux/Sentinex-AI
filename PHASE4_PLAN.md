# PHASE 4 PLAN: tools, policy engine, safe actions

Status: written 2026-12-16, built in the same session. Source: ARCHITECTURE §3, §4, §5.

Goal: Sentinex can act on the PC, safely, starting with read-only tools. The LLM never authorizes anything: deterministic code decides.

| # | Task | Test |
|---|------|------|
| 4.1 | `core/tools.py`: `Tool` base, `ToolRegistry`. | Unit tests |
| 4.2 | `security/policy.py`: `PolicyEngine.evaluate(action)`: unknown tool DENY, PathGuard result applied to every path arg, tier rules (§5), remote origin stricter. Pure. | Table-driven tests |
| 4.3 | `core/executor.py`: validate args -> policy -> confirm if needed -> run (e-stop checkpoint) -> verify -> audit -> `action.*` events. | Tests: deny stops, confirm approved/denied, e-stop, bad args, verify failure reported |
| 4.4 | Tier-1 tools: `list_folder`, `read_text_file` (size cap), `find_files` (cap), `system_status`. All paths through PathGuard. | Tests incl. blocked paths denied |
| 4.5 | `core/intent.py`: rule-based commands -> ActionRequest (no LLM planning yet; a 3B model is not trusted to emit actions). Orchestrator runs matched intents, else chats. | Intent and orchestrator tests |
| 4.6 | Phase 4 sign-off in TEST_RESULTS.md. | Full suite |

Not in Phase 4: write/delete/launch tools, PowerShell, browser, LLM-generated plans (later phases, each with its own plan).
