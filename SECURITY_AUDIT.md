# SECURITY AUDIT (Phase 8, 2026-12-16)

Scope: everything built in phases 1-7 against the original rules (fail-closed paths, PolicyEngine as sole authority, model never chooses actions, page/file text is data, no secrets in logs, remote read-only and off). Method: code reading, adversarial scripts against the real config, measurements on this PC, and regression tests. "Verified" = I ran it; "Not verified" = I could not.

## Findings (all fixed unless stated)
| ID | Severity | Finding | Evidence | Fix / test |
|----|----------|---------|----------|------------|
| S-1 | Medium | URL confusion: `https://evil.com\.wikipedia.org/` passed the allowlist (Python reports host `evil.com\.wikipedia.org`, which ends with `.wikipedia.org`), but browsers treat `\` as `/` and would open evil.com via `open_url`. | Reproduced with `urlsplit`. | UrlGuard now rejects non-ASCII, whitespace, control chars, backslashes and any host that is not plain DNS labels. 16 attack URLs in tests/test_security_audit.py. |
| S-2 | Medium | Secret/key files outside the fixed `deny_paths` were readable/writable: `.env`, `id_rsa`, `*.pem/.key/.pfx/.kdbx`, `credentials*.json`, `token*.json`, `.netrc`, `data\remote.json` (anywhere on C:\Users\Faida or D:\). | Fuzz run: `D:\Sentinex\.env` and `data\remote.json` returned ALLOW. | PathGuard denies these names read and write. 38 test cases + normal-file regression cases. |
| S-3 | Medium | Sentinex's own audit log, databases and settings (`audit.jsonl`, `*.db`, `settings.json`) were free-write targets for `write_text_file` under `data\`. | Fuzz: WRITE allow. | Denied for tools (reading stays possible). Tests. |
| S-4 | Low | Chat-bubble `who` name was inserted as HTML unescaped; `'`/`>` not escaped. | Code reading. | `html.escape` on both; GUI test. |
| S-5 | Low | My new chat-guard regexes took 654 ms on an 8000-char adversarial input (quadratic). | Measured. | Scan capped to 600 chars (reply 4000); speed tests (all parsers < 0.5 s total on 8000-char junk). |
| S-6 | Low (reliability) | Remote server answered 404/400 without reading the request body, so Windows reset the connection (flaky test). | Test failure reproduced 2 times. | Body drained (<=64 KB) before replying. |
| S-7 | High (functional) | The 3B model invented tasks, file contents and actions for phrases the parser missed. | Live tests by user. | See "Anti-invention guard" below. |

## Verified OK
- **Path traversal**: about 50 forms run against the real config (`..`, mixed slashes, case, trailing dots/spaces, 8.3 names, `\\?\`, `\\.\`, UNC, ADS `::$DATA`, NUL byte, reserved device names, relative paths, drive-relative `C:x`): all denied or confined to allowed roots. A directory junction pointing at C:\Windows is resolved and denied (real junction created in a test, then removed). `find_files` does not follow junctions.
- **Remote reachability**: server bound to 127.0.0.1 only; connecting to this PC's LAN addresses (192.168.100.28, 192.168.56.1) timed out; code refuses any non-loopback bind (tests incl. `0.0.0.0`, `::`, `127.0.0.1.evil.com`); shipped config `enabled: false`. Ollama listens on 127.0.0.1:11434 (netstat).
- **Secrets in logs**: real `audit.jsonl` (126 entries, hash chain intact) holds only tool name, rule id, flags, character counts; never arguments or content. `sentinex.log` holds only library messages. Redaction of key names and key-shaped values tested. Memory notes and reminders refuse secret-looking text.
- **Model cannot act**: `parse_intent` is only ever called on user text (and remote text). Test scans the source so model output is never parsed. Chat model has no tools.
- **Prompt injection**: page text goes to the model only for `summarise`, marked untrusted, model has no tools, reply is not parsed. Calendar, tasks, reminders and notes are shown verbatim by code, not given to the model. Memory notes (user-authored only) are the one place user-stored text enters the chat prompt, framed as facts. Test: injected page text cannot trigger any action. Text shown in the chat window is HTML-escaped.
- **Audit tamper evidence**: edits are detected (test).

## Anti-invention guard (S-7)
1. `core/chat_guard.py` layer 1: if the message looks like an action or a lookup of the user's own data (file/folder/task/reminder/agenda/note/system words with action or lookup verbs, plus install/send/shutdown etc.) but matched no command, a fixed reply is returned and the model is never called. 30 must-refuse phrases, 4 online-lookup phrases, 16 normal-chat phrases that must still reach the model (tests).
2. Layer 2: if the model's reply still claims an action ("I've added...", "Done!") or states user data ("you have 3 tasks", "contents of the file"), it is replaced by the fixed reply and not kept in history.
3. Layer 3: the system prompt says the model cannot see user data and must never state or invent it.
Known limits: English (plus a few Swahili words) only; a phrasing without any trigger word (e.g. "what should I buy tomorrow") still reaches the model, so layer 2/3 are the only protection there; layer 2 uses patterns and will miss creative wording; ordinary chat that merely mentions a trigger word with an action verb gets the fixed reply (false positive, accepted).

## Residual risks and NOT verified
- No OS sandbox: path rules are application-level, same user rights. Time-of-check/time-of-use races (swapping a folder for a junction between check and read) were not tested.
- Audit log is tamper-evident, not tamper-proof: someone with file access can rewrite the whole chain. No external anchor.
- Remote (if enabled later): no TLS (needs your private tunnel), lockout is global so a stranger could lock you out for 5 min, one shared token. Not exposed today.
- `open_url`: the allowlisted site itself could redirect the browser elsewhere; Sentinex only checks the first address.
- Web summaries are model text built from a third-party page; they are not claim-filtered and could repeat misleading page content.
- TLS certificate failure behaviour and real-site fetching were not tested (no internet use in tests).
- Dependencies were not scanned for known CVEs (needs network tooling not installed).
- Voice: a mis-heard command goes through the same parser and approvals; hand-tested only by you.
- Tool exceptions are logged with a traceback and shown to the user as text; I did not audit every exception message for echoed content.
