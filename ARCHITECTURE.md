# ARCHITECTURE

Status: v1 (Task 1.2, 2026-12-16). Updated as each phase lands.

## 1. Principles

- **Single process, event-driven.** One Python 3.11 process. Modules talk through an in-process **Event Bus** and typed service interfaces, never by reaching into each other's internals.
- **Local-first.** Wake word, VAD, STT and simple commands never leave the PC. Cloud models only get minimal, redacted text.
- **The LLM proposes; deterministic code decides.** All actions pass `security.PolicyEngine`. LLM output is never an authorization.
- **Typed contracts.** Every tool, event and request is a Pydantic model. Modules are testable alone with fakes.
- **Everything on D:.** Code, venv, models, DB, logs and exports live under `D:\Sentinex`.

## 2. Diagram

```
                         ┌───────────────────────────────────────────────┐
  Local user ──────────▶ │ interface/ (PySide6 dashboard)                │
  (mouse, keys, voice)   │ conversation · tasks · perf · memory ·        │
                         │ permission approvals · settings · diagnostics │
                         │ [Start] [Pause] [EMERGENCY STOP]              │
                         └───────────────┬───────────────────────────────┘
  Phone browser ──HTTPS──▶ remote/ (Cloudflare Tunnel, pairing tokens,
  (Galaxy S10)            remote policy: > Tier 1 always confirms)
                                         │ UserRequest
  Mic ─▶ voice/ ─────────────────────────┤
   VAD ▶ wake word "Hi, Sentinex" / PTT  │ (transcript)
   ▶ STT (faster-whisper)                ▼
                         ┌───────────────────────────────────────────────┐
                         │                 EVENT BUS                     │
                         └──┬──────────┬──────────┬─────────────┬────────┘
                            ▼          ▼          ▼             ▼
                 ┌─────────────────┐ ┌──────────┐ ┌───────────┐ ┌─────────────┐
                 │ core/           │ │ ai/      │ │ memory/   │ │ monitoring/ │
                 │ intent parser   │◀▶ router   │ │ SQLite on │ │ perf, tokens│
                 │ context manager │ │ Ollama   │ │ D:, prefs,│ │ resources,  │
                 │ planner         │ │ free     │ │ history,  │ │ diagnostics │
                 │ orchestrator    │ │ cloud    │ │ semantic  │ └─────────────┘
                 │ verifier        │ │ token    │ │ retrieval │
                 │ recovery        │ │ tracker  │ └───────────┘
                 └───────┬─────────┘ └──────────┘
                         │ ActionRequest (proposed by plan)
                         ▼
          ┌───────────────────────────────────────────────────────┐
          │ security/  POLICY ENGINE  (sole authority)            │
          │ tiers 1–4 · allowlists · blacklist · path guard ·     │
          │ BLOCKED PARTITIONS · confirmations · audit · e-stop   │
          └───────────────┬───────────────────────────────────────┘
                          │ Decision: ALLOW / CONFIRM / DENY
                          ▼
          ┌───────────────────────────────────────────────────────┐
          │ core/ TOOL REGISTRY (Pydantic-typed tools)            │
          ├──────────┬──────────┬──────────────┬─────────────────┤
          │ windows/ │ browser/ │ productivity/│ attention/      │
          │ apps,    │ Playwright│ tasks, notes,│ triage, phone   │
          │ windows, │ Chrome / │ reminders,   │ notifs, Gmail,  │
          │ files,   │ Edge     │ Google OAuth │ Calendar, push  │
          │ storage, │          │              │                 │
          │ templated│          │              │                 │
          │ PowerShell│         │              │                 │
          └──────────┴──────────┴──────────────┴─────────────────┘
                          │ ToolResult ─▶ verifier ─▶ reply ─▶ TTS (Piper) ─▶ speaker
```

## 3. Request lifecycle

1. **Input:** a `UserRequest` (text, voice transcript or remote) is published with its `origin` (`local_ui`, `voice`, `remote`).
2. **Intent:** core classifies it, using rules first and then the tiny local model.
3. **Plan:** simple intents map straight to one tool. Complex ones go to `ai.Router` for a plan, which is a list of `ActionRequest`.
4. **Validate:** the arguments are parsed into the tool's Pydantic input model. Invalid → stop.
5. **Authorize:** `PolicyEngine.evaluate(action, origin)` → `Decision`. CONFIRM shows the exact operation and impact in the permission panel (or on the phone). DENY stops.
6. **Execute:** the tool runs. Destructive ops trigger a backup first.
7. **Verify:** `ResultVerifier` checks the effect (for example, the file exists or the process started).
8. **Recover or stop:** on failure, recovery is tried once, then the plan stops and reports honestly.
9. **Report:** the reply goes to the UI and TTS. Every step goes to the audit log.

## 4. Interface contracts

All types are Pydantic v2 models. Names are stable; fields may grow.

### Shared types (`core/types.py`)
| Type | Key fields |
|---|---|
| `UserRequest` | `id, text, origin: Origin, language: str, ts` |
| `ActionRequest` | `id, tool: str, args: dict, reason: str, origin: Origin, plan_id` |
| `Decision` | `outcome: ALLOW / CONFIRM / DENY, tier: 1-4, rule_id, explanation` |
| `ToolResult` | `ok: bool, data: dict, error: str or None, verified: bool` |
| `Event` | `topic: str, payload: BaseModel, ts, source_module` |

### Event bus (`core/bus.py`)
- `publish(event: Event) -> None` · `subscribe(topic: str, handler) -> Subscription`
- Handlers run off the GUI thread. The GUI receives events via a Qt signal bridge.
- Core topics: `request.received`, `plan.created`, `action.proposed`, `action.decided`, `action.executed`, `action.verified`, `reply.ready`, `voice.state`, `system.estop`, `system.pause`.

### security/ (Phase 1 baseline, hardened in Phase 8)
- `PolicyEngine.evaluate(action: ActionRequest) -> Decision`. Pure and deterministic; never calls an LLM.
- `PathGuard.check(path, mode: READ / WRITE) -> Decision`. Resolves symlinks and `..`, enforces the folder allowlist, and **always denies the 4 blocked partitions** (by GPT type GUID: EFI `c12a7328-…`, MSR `e3c9e316-…`, Recovery `de94bba4-…`, plus any volume without a drive letter).
- `Confirmations.request(action, decision) -> bool`. Blocks until the user answers or it times out (timeout counts as a deny).
- `AuditLog.record(entry)`. Append-only, at `data\logs\audit.jsonl`.
- `EmergencyStop.trigger()`. Cancels running tools, mutes TTS, closes the mic and publishes `system.estop`.

### core/
- `ToolRegistry.register(tool: Tool)` · `get(name) -> Tool`. `Tool` has `name, tier, InputModel, OutputModel, run(input) -> ToolResult, verify(input, result) -> bool`.
- `Orchestrator.handle(req: UserRequest) -> None`. Runs the lifecycle in §3.

### ai/ (Phase 3)
- `Provider.complete(messages, *, max_tokens, temperature) -> Completion(text, tokens_in, tokens_out, provider, model)`.
- `Router.choose(task: TaskProfile) -> Provider`. Uses privacy, complexity and availability. `private=True` → local only.
- `TokenTracker.record(completion)`. Writes to the DB and summarizes into TOKEN_USAGE.md.

### voice/ (Phase 2)
- `VoiceService.start_listening() / stop_listening() / speak(text, lang) / barge_in()`
- Publishes `voice.state` (`OFF, IDLE, WAKE, LISTENING, THINKING, SPEAKING`) and `request.received`.

### memory/ (Phase 5)
- `MemoryStore.add / search(query, k) / delete(id) / export(path)`. No secrets are stored; values are checked before writing.

### windows/ (Phase 4), browser/, productivity/, remote/, attention/ (Phase 7)
- Each exposes only `Tool` subclasses to the registry. **No module runs a shell string.** PowerShell runs only through `windows.ApprovedExecutor.run(template_id, typed_args)`.

### monitoring/ (Phase 1 baseline)
- `SystemMonitor.snapshot() -> Snapshot(cpu, ram, disk_per_volume, ollama_up)`. Read-only, every 2 s, published as `monitor.snapshot`.

### interface/ (Phase 1)
- Listens to events only. It never calls tools directly: it sends `UserRequest`s and confirmation answers.

## 5. Permission tiers (defaults; user-configurable)

| Tier | Meaning | Default handling | Examples |
|---|---|---|---|
| 1 | Read-only | Allow (local); allow (remote) | system stats, file search, read-only web research |
| 2 | Low-risk | Allow locally; confirm if remote | open a non-restricted app, write on D: |
| 3 | Confirmation | Always confirm | write under C:\Users\Faida, form submit, downloads, email drafts → send |
| 4 | Privileged / destructive | Confirm + backup first; some ops always denied | delete, uninstall, settings changes |
| — | Hard-blocked | Always DENY, not configurable | blocked partitions, disabling Defender/RAV, UAC bypass, raw LLM PowerShell |

## 6. Threading

- Qt main thread: UI only.
- Worker pool (`concurrent.futures`): tools, AI calls, scans.
- Dedicated audio thread (Phase 2).
- Emergency stop sets a shared cancel flag that every long task checks.

## 7. Data locations

| Item | Path |
|---|---|
| Database | `D:\Sentinex\data\sentinex.db` |
| Logs / audit | `D:\Sentinex\data\logs\` |
| Exports / backups | `D:\Sentinex\data\exports\` |
| Models (Ollama, whisper, Piper, wake word) | `D:\Sentinex\models\` |
| Config (allowlists, tiers, settings) | `D:\Sentinex\config\*.yaml` |

`data\` and `models\` are git-ignored.
