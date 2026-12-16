"""Builds and holds the shared services. Created once at startup; injected everywhere."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from core.bus import EventBus
from core.settings import Settings, SettingsStore
from security.audit import AuditLog
from security.confirmations import ConfirmationBroker
from security.estop import SystemControl
from security.partitions import BlockedSet
from security.path_guard import FolderPolicy, PathGuard

BASE = Path(__file__).resolve().parent.parent


@dataclass
class AppContext:
    base: Path
    bus: EventBus
    audit: AuditLog
    control: SystemControl
    guard: PathGuard
    confirmations: ConfirmationBroker
    settings_store: SettingsStore
    settings: Settings
    pool: ThreadPoolExecutor

    @property
    def data_dir(self) -> Path:
        return self.base / "data"


def build_context(base: Path = BASE, blocked: BlockedSet | None = None) -> AppContext:
    data = base / "data"
    (data / "logs").mkdir(parents=True, exist_ok=True)
    bus = EventBus()
    audit = AuditLog(data / "logs" / "audit.jsonl")
    control = SystemControl(bus, audit)
    guard = PathGuard(FolderPolicy.load(base / "config" / "folders.yaml"), blocked)
    store = SettingsStore(data / "settings.json")
    return AppContext(
        base=base, bus=bus, audit=audit, control=control, guard=guard,
        confirmations=ConfirmationBroker(bus, audit, control),
        settings_store=store, settings=store.load(),
        pool=ThreadPoolExecutor(max_workers=4, thread_name_prefix="sentinex"),
    )
