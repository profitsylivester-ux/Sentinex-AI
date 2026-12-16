# PHASE 8 PLAN: security review, testing, optimization

Written 2026-12-16. Rule (user, from now on): commit and push only in a command that runs the full suite first and stops if it fails (`pytest -q && git commit && git push`).

| # | Task | Output |
|---|------|--------|
| 8.1 | Security audit against the original rules: path traversal, prompt injection (page text, calendar, tasks, memory notes, reminders), secrets in logs/audit/reply/history, remote server reachability, tool/policy bypass paths, supply chain of tools. Each finding: evidence, severity, fix or "not verified". | SECURITY_AUDIT.md + tests for each bug |
| 8.2 | Anti-invention guard: model must never state facts about files, tasks, reminders, agenda, notes, system status, or claim an action was done. Two layers: (a) a rule-based "looks like an action/lookup request but matched no command" refusal that never reaches the model; (b) output check that blocks model replies claiming actions/data when no tool ran; plus prompt rule. | Code + tests |
| 8.3 | Test coverage gaps: measure coverage, add tests for uncovered security-relevant code. | Coverage numbers before/after |
| 8.4 | Performance on this PC (measured, not guessed): import/startup time, memory (RSS), chat latency (first token, total), STT/TTS timings if models load, intent/policy overhead. | PERFORMANCE.md with real numbers; fixes only where measured need |
| 8.5 | Manual verification list for the user. | MANUAL_CHECKS.md |
| 8.6 | Status files, report. | PROJECT_STATUS / NEXT_STEP |

Not in scope: Phase 9 (packaging/startup) - not started until the user says so.
