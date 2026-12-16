#!/bin/sh
# Usage: ./ship.sh "commit message". Commits and pushes ONLY if the full suite passes in this same command.
cd "$(dirname "$0")" || exit 1
.venv/Scripts/python -m pytest -q > data/tmp/last_pytest.txt 2>&1 || { tail -15 data/tmp/last_pytest.txt; echo "TESTS FAILED: nothing committed"; exit 1; }
tail -1 data/tmp/last_pytest.txt
git add -A 2>/dev/null
git commit -q -m "$1

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" 2>&1 | grep -v warning
git push 2>&1 | tail -1
