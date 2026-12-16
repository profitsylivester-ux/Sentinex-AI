"""Sentinex entry point:  D:\\Sentinex\\.venv\\Scripts\\python.exe D:\\Sentinex\\sentinex.py"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))


def main() -> int:
    (BASE / "data" / "logs").mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[RotatingFileHandler(BASE / "data" / "logs" / "sentinex.log", maxBytes=2_000_000,
                                      backupCount=3, encoding="utf-8")],
    )
    from PySide6.QtWidgets import QApplication

    from core.app_context import build_context
    from interface.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Sentinex")
    ctx = build_context(BASE)
    from voice.factory import build_voice_service
    try:
        voice = build_voice_service(ctx)
    except Exception:
        logging.getLogger("sentinex").exception("voice unavailable")
        voice = None
    win = MainWindow(ctx, voice)
    win.show()
    win.maybe_first_run()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
