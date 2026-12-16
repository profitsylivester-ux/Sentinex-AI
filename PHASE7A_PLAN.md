# PHASE 7a PLAN: read-only browser

Written 2026-12-16. Goal: fetch and summarise text from allowlisted web pages. Read-only: no logins, no forms, no downloads, no cookies, no stored credentials.

| # | Task | Test |
|---|------|------|
| 7a.1 | `config/web.yaml` domain allowlist + `web/guard.py` UrlGuard: https only, no user:pass@, port 443 only, host must match allowlist (exact or subdomain), no IP-literal hosts, no localhost/.local/.internal, no file:, no non-https. | Table tests |
| 7a.2 | `web/fetch.py`: Fetcher interface, FakeFetcher, RealFetcher: resolves DNS itself, refuses any non-global IP (private, loopback, link-local, CGNAT), connects to that IP (pinned, TLS SNI = host), re-checks every redirect hop (max 3), 10 s timeout, 1.5 MB cap, text/html or text/plain only, no cookies, generic User-Agent. | Fake transport tests: private IP, redirect to bad host, size cap, content type |
| 7a.3 | `web/text.py`: stdlib HTML to text (drops script, style, forms, iframes), title, 20k char cap. | Unit tests |
| 7a.4 | Tools `fetch_page` (tier 1) and `open_url` (tier 2, opens default browser, allowlisted only). `Tool.urls()` hook; PolicyEngine denies bad URLs before anything runs. | Policy + executor tests |
| 7a.5 | Intents: `read|fetch|summarise <url>`, `open <url>`. Summary = local model with the page text marked as untrusted data; the model has no tools, so page text cannot trigger actions. | Intent + orchestrator tests |
| 7a.6 | Wire, sign-off, manual live-check list. | Full suite |

Known limit: Python's stdlib cannot run JavaScript, so JS-only pages return little text. Residual risk: an allowlisted site that itself serves hostile text; mitigated by treating text as data and giving the model no tools.

## Manual live-check list (needs internet; run the app: `.venv\Scripts\python.exe sentinex.py`)
1. `read https://en.wikipedia.org/wiki/Zanzibar` -> title, URL and first 1500 characters of text.
2. `summarise https://www.python.org/about/` -> 2-4 sentence summary from the local model.
3. `open https://www.python.org` -> default browser opens that page (tier 2, no prompt).
4. Must be refused with a reason: `read https://example.com` (not allowlisted), `read http://python.org` (not https), `read https://127.0.0.1`, `open file:///C:/Windows/win.ini`, `read https://python.org:8443`.
5. `read https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe` -> refused (not a text page, no download).
6. Add a domain to config/web.yaml, restart, confirm it works; remove it, confirm it is refused.
7. Check the audit log shows each fetch and each denial.

## Status: 7a.1-7a.6 done. 255 tests (69 new, none need internet).
