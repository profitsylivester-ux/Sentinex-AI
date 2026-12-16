import sys
from pathlib import Path

# Make project packages importable when running `pytest` from the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


import hashlib  # noqa: E402

import pytest  # noqa: E402

_REAL = Path(__file__).resolve().parent.parent / "data"
_WATCH = ["settings.json", "memory.db", "reminders.db", "tasks.md", "calendar.ics"]


def _snap():
    out = {}
    for n in _WATCH:
        p = _REAL / n
        out[n] = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
    return out


@pytest.fixture(scope="session", autouse=True)
def _real_user_data_is_never_touched():
    """The whole suite must leave the real data folder (settings, memory, reminders, tasks, calendar) byte-identical."""
    before = _snap()
    yield
    after = _snap()
    changed = [n for n in _WATCH if before[n] != after[n]]
    assert not changed, f"tests modified REAL user data: {changed}"
