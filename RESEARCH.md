# RESEARCH

Status: STUB. Each mandate is researched before its phase, with sources cited.

| # | Mandate | Phase | Status |
|---|---------|-------|--------|
| 1 | GitHub survey (A–G) | 1–3 | Not started |
| 2 | Free-tier cloud providers (quotas, limits, context) | 3 | Not started |
| 3 | Swahili TTS, openWakeWord training, whisper small vs base latency | 2 | Not started |
| 4 | Android notifications/missed calls, free push route | 7 | Not started |
| 5 | GUI stack (PySide6 vs alternatives), Playwright on Chrome/Edge | 1 / 7 | GUI done (R-5a); Playwright in Phase 7 |
| 6 | Ollama inventory | 3 | Done: no models present (2026-12-16) |

---

## R-5a. GUI stack (Task 1.3, 2026-12-16)

**Need:** dark, futuristic, native Windows desktop dashboard; animated voice visualizer; Python 3.11; $0; runs well on Iris Xe.

| Option | License | Py 3.11 / Win | Footprint | Fit | Verdict |
|---|---|---|---|---|---|
| **PySide6 6.12.1** (Qt for Python, official) | LGPL-3 / GPL; commercial use OK under LGPL with dynamic linking | Yes: `cp310-abi3-win_amd64` wheels on PyPI | Essentials pkg ~100 MB installed | Full widget set, QSS styling, QPainter/QPropertyAnimation for visuals, Qt signal bridge for threads | **Chosen** |
| PyQt6 | GPL-3 or paid commercial | Yes | Similar | Same Qt, stricter license | Rejected: license |
| Electron / Tauri + web UI | MIT | Needs separate Node/Rust stack + IPC to Python | Electron ~150 MB+ RAM per window | Pretty, but adds a second runtime and a bridge | Rejected: complexity |
| Flet (Flutter) | Apache-2 | Yes | Moderate | Younger, fewer desktop integrations (tray, native dialogs) | Rejected: maturity |
| Dear PyGui | MIT | Yes | Small | Immediate-mode, GPU-oriented, weak for forms/settings | Rejected: widgets |

**Decision:** PySide6-Essentials 6.12.1 (QtCore, QtGui, QtWidgets, QtNetwork). Add PySide6-Addons only if a later feature needs it (e.g. QtCharts, QtMultimedia).

Sources: PyPI `pip index versions PySide6` (6.12.1 latest, run 2026-12-16); https://pypi.org/project/PySide6/ ; https://doc.qt.io/qtforpython-6.11/release_notes/pyside6_release_notes.html ; https://pypi.org/project/PySide6-Essentials

## R-6a. Storage baseline findings (2026-12-16, read-only; recommendations only, nothing changed)

- C:\Users\Faida = 217 GB: AppData 67.3 GB, Desktop 53.0 GB, VirtualBox VMs 32.6 GB, Downloads 19.5 GB, **.git 14.1 GB** (a git repo at the profile root, likely accidental), .local 8.0 GB, .vscode 4.3 GB, .platformio 2.7 GB.
- Cache-like data under the profile: 14.7 GB (candidates for a later, approved cleanup).
- D:\ = 3.3 GB used (school 2.4 GB, music 0.65 GB).
- Biggest C: relief candidates for later review: move VirtualBox VMs (32.6 GB) to D:, review the 14 GB profile-root .git, clear caches. All need explicit approval; none is automatic.
