"""Read-only system snapshot: CPU, RAM, C:/D: usage, Ollama reachability.

Only drive letters C and D are queried, so hard-blocked partitions are never touched.
"""

from __future__ import annotations

import urllib.request

import psutil
from pydantic import BaseModel

MONITORED_DRIVES = ("C:\\", "D:\\")
OLLAMA_URL = "http://127.0.0.1:11434/api/version"


class DiskUsage(BaseModel):
    drive: str
    total_gb: float
    free_gb: float
    percent: float


class Snapshot(BaseModel):
    cpu_percent: float
    ram_used_gb: float
    ram_total_gb: float
    ram_percent: float
    disks: list[DiskUsage]
    ollama_up: bool
    process_rss_mb: float


def _gb(n: int) -> float:
    return round(n / 1024**3, 1)


def ollama_up(timeout: float = 0.5) -> bool:
    try:
        with urllib.request.urlopen(OLLAMA_URL, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def snapshot(check_ollama: bool = True) -> Snapshot:
    vm = psutil.virtual_memory()
    disks = []
    for d in MONITORED_DRIVES:
        try:
            u = psutil.disk_usage(d)
            disks.append(DiskUsage(drive=d[:2], total_gb=_gb(u.total), free_gb=_gb(u.free), percent=u.percent))
        except OSError:
            pass
    return Snapshot(
        cpu_percent=psutil.cpu_percent(interval=None),
        ram_used_gb=_gb(vm.used),
        ram_total_gb=_gb(vm.total),
        ram_percent=vm.percent,
        disks=disks,
        ollama_up=ollama_up() if check_ollama else False,
        process_rss_mb=round(psutil.Process().memory_info().rss / 1024**2, 1),
    )
