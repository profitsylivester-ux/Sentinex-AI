# PHASE 7d PLAN: remote (read-only, off by default)

Written 2026-12-16. Goal: ask Sentinex simple read-only questions from another device. NOT a remote control.

Design choices (security first):
- **Off by default** (`config/remote.yaml: enabled: false`). The server binds to 127.0.0.1 only; code refuses any other bind address. To reach it from a phone you put your own private tunnel in front (Tailscale, Cloudflare Tunnel, SSH): your choice and your account, not built here.
- **Auth**: one pairing token (`python -m remote.pair` prints it once; only its SHA-256 is stored in data\remote.json). Constant-time compare, lockout after 5 failures for 5 minutes, rate limit 20 requests/min.
- **Allowlist**: only `system_status`, `read_agenda`, `list_tasks`, `list_reminders` can run remotely. Everything else (writes, web, notes, chat, cancel) is refused with a message. No language model is involved, so there is no prompt-injection surface. Commands go through the normal parser, PolicyEngine and executor (Origin.REMOTE, audited).
- Refused while e-stop or pause is active. Request body max 2 KB, reply max 1500 chars, JSON only.

| # | Task | Test |
|---|------|------|
| 7d.1 | `remote/auth.py`: TokenStore (hash only), lockout, rate limit with injected clock. | Auth tests |
| 7d.2 | `remote/gateway.py`: transport-independent `handle(token, text)`; allowlist; origin REMOTE; e-stop refusal. | Gateway tests |
| 7d.3 | `remote/server.py`: loopback-only HTTP wrapper; `remote/pair.py` CLI. | Real loopback server test |
| 7d.4 | Wire into sentinex.py only if enabled; manual checks; sign-off. | Full suite |

Not built: push notifications to a phone, a phone app, any outbound connection (Telegram/WhatsApp bots need accounts/tokens only you can create), remote writes or approvals.

## Manual live-check list
1. `D:\Sentinex\.venv\Scripts\python.exe -m remote.pair` -> copy the token (shown once).
2. Set `enabled: true` in config/remote.yaml, start the app.
3. From PowerShell on the same PC: `Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8765/command -ContentType application/json -Headers @{Authorization="Bearer <token>"} -Body '{"text":"status"}'` -> CPU/RAM reply.
4. Same call with `"text":"open notepad"` -> 403 with help text; wrong token x5 -> 429 lockout.
5. Press E-stop in the app -> remote returns 503.
6. `-m remote.pair --revoke` -> all remote calls return 401. Set `enabled: false` afterwards if you do not want it on.
7. Phone access (optional, your choice): put your own private tunnel (Tailscale/Cloudflare Tunnel) in front of 127.0.0.1:8765. Not built or configured here.

## Status: 7d.1-7d.4 done. 315 tests pass. Off by default. No outbound connections, no phone app, no remote writes.
