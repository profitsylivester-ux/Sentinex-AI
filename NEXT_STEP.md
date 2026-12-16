# NEXT_STEP

**Exact next task: finish Task 1.9 (dashboard test).**

1. Confirm PySide6 imports:
   `D:\Sentinex\.venv\Scripts\python.exe -c "import PySide6; print(PySide6.__version__)"`
   If it fails, re-run: `D:\Sentinex\.venv\Scripts\python.exe -m pip install --find-links D:\Sentinex\data\wheels "PySide6-Essentials==6.12.1"`
2. Run the full suite: `cd D:\Sentinex; .\.venv\Scripts\python.exe -m pytest -q`
   Expected: core, path guard, audit/e-stop, storage scan, and GUI tests (tests/test_gui.py) pass.
3. Fix any failures, then run the app once offscreen-free to check it opens: `.\.venv\Scripts\python.exe sentinex.py` (close the window after checking).
4. Commit the verified GUI and settings files and push to origin main.
5. Record results in TEST_RESULTS.md and proceed to Task 1.10 (Storage Intelligence panel and Phase 1 sign-off checklist).

**Prompt for a new session:**
> Read PROJECT_STATUS.md and NEXT_STEP.md in D:\Sentinex, then continue from NEXT_STEP.md. Work autonomously, verify tests yourself, ask only when blocked, and report what is done and not done at any problem.
