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
    ctx.audit.record("settings_loaded", detail={"language": ctx.settings.language,
                                               "changed_outside_sentinex": ctx.settings_store.external_changes})
    from voice.factory import build_voice_service
    try:
        voice = build_voice_service(ctx)
    except Exception:
        logging.getLogger("sentinex").exception("voice unavailable")
        voice = None
    from ai.ollama import OllamaProvider
    from ai.router import Router
    from ai.tokens import TokenTracker
    from core.orchestrator import Orchestrator
    provider = OllamaProvider(ctx.settings.chat_model)
    tracker = TokenTracker(ctx.data_dir / "tokens.db")
    from core.executor import ActionExecutor
    from core.tools import ToolRegistry
    from security.policy import PolicyEngine
    from tools.fs_tools import FindFiles, ListFolder, ReadTextFile, SystemStatus
    from memory.store import MemoryStore
    from tools.memory_tools import Forget, Recall, Remember
    from tools.write_tools import MakeFolder, OpenApp, WriteTextFile
    memory = MemoryStore(ctx.data_dir / "memory.db")
    from tools.web_tools import FetchPage, OpenUrl
    from web.fetch import RealFetcher
    from web.guard import UrlGuard
    url_guard = UrlGuard.load(BASE / "config" / "web.yaml")
    from tools.productivity_tools import ListTasks, ReadAgenda, load_paths
    prod = load_paths(BASE / "config" / "productivity.yaml")
    from attention.service import ReminderService
    from attention.store import ReminderStore
    from tools.reminder_tools import AddReminder, CancelReminder, ListReminders
    reminders = ReminderStore(ctx.data_dir / "reminders.db")
    from tools.mic_tools import MicTest
    from voice.mic import current_choice, record_seconds

    def _mic_recorder():
        choice = current_choice(ctx.settings.microphone)
        label = choice.device.label() if choice.device else "the system default input"
        return record_seconds(choice.index), label
    registry = ToolRegistry()
    for t in (ListFolder(), ReadTextFile(), FindFiles(ctx.guard), SystemStatus(),
              Remember(memory), Recall(memory), Forget(memory),
              WriteTextFile(ctx.data_dir / "backups"), MakeFolder(), OpenApp(),
              FetchPage(RealFetcher(url_guard)), OpenUrl(),
              ReadAgenda(prod.get("calendar_file")), ListTasks(prod.get("tasks_file")),
              AddReminder(reminders), ListReminders(reminders), CancelReminder(reminders), MicTest(_mic_recorder)):
        registry.register(t)
    actions = ActionExecutor(ctx.bus, ctx.control, registry, PolicyEngine(registry, ctx.guard, url_guard),
                             ctx.confirmations, ctx.audit)
    ctx.orchestrator = Orchestrator(ctx.bus, ctx.control, Router([provider]), tracker, ctx.pool, actions=actions, memory=memory,
                                  user_name=ctx.settings.user_name)
    reminder_service = ReminderService(ctx.bus, ctx.control, reminders)
    reminder_service.start()
    app.aboutToQuit.connect(reminder_service.shutdown)
    import yaml
    rcfg = yaml.safe_load((BASE / "config" / "remote.yaml").read_text(encoding="utf-8")) or {}
    if rcfg.get("enabled") is True:  # off by default; loopback only
        from remote.auth import Guard, TokenStore
        from remote.gateway import RemoteGateway
        from remote.server import make_server, serve_in_thread
        rsrv = make_server(RemoteGateway(Guard(TokenStore(ctx.data_dir / "remote.json")), actions, ctx.control, ctx.audit),
                           int(rcfg.get("port", 8765)))
        serve_in_thread(rsrv)
        app.aboutToQuit.connect(rsrv.shutdown)
    win = MainWindow(ctx, voice, brain=True)
    win.show()
    win.maybe_first_run()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
