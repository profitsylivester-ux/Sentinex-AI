"""Create (or replace) the remote pairing token: `python -m remote.pair [--revoke]`."""

import sys
from pathlib import Path

from remote.auth import TokenStore

if __name__ == "__main__":
    store = TokenStore(Path(__file__).resolve().parent.parent / "data" / "remote.json")
    if "--revoke" in sys.argv:
        store.revoke(); print("Remote token revoked.")
    else:
        print("Pairing token (shown once; keep it private):\n" + store.create())
