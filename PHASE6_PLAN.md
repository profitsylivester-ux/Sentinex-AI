# PHASE 6 PLAN: write and launch tools

Written 2026-12-16. Goal: Sentinex can create files/folders and open a few apps, safely. No delete, no PowerShell, no arbitrary programs.

| # | Task | Test |
|---|------|------|
| 6.1 | `Tool.tier_for(input)` hook so a tool's tier can depend on the call; policy uses it. | Policy test |
| 6.2 | `write_text_file`: new file = tier 2 (free on D:, confirm under C:\Users\Faida via PathGuard); overwrite = tier 3 confirm, with automatic backup to data\backups first. Never touches Sentinex code except data\. | Tests: new, exists, overwrite+backup, denied paths |
| 6.3 | `make_folder`. | Tests |
| 6.4 | `open_app`: fixed allowlist (notepad, calculator, paint, explorer); no arguments from the user, no shell. | Fake launcher tests |
| 6.5 | Intents for the above. | Intent tests |
| 6.6 | Wire in sentinex.py; sign-off. | Full suite |

Rules: nothing runs from LLM output; every action goes through the PolicyEngine; failures are reported honestly.
