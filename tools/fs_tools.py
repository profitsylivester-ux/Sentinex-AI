"""Tier-1 read-only tools. Every path goes through PathGuard via Tool.paths()
and again for each folder visited during a search."""

from __future__ import annotations

import fnmatch
import os
from pathlib import Path

import psutil
from pydantic import BaseModel, Field

from core.tools import Tool
from core.types import AccessMode, Outcome, Tier, ToolResult
from security.path_guard import PathGuard


class PathIn(BaseModel):
    path: str = Field(min_length=1, max_length=500)


class ReadIn(PathIn):
    max_bytes: int = Field(default=20_000, ge=1, le=100_000)


class FindIn(BaseModel):
    root: str = Field(min_length=1, max_length=500)
    pattern: str = Field(min_length=1, max_length=100)


class Empty(BaseModel):
    pass


class ListFolder(Tool):
    name, tier, InputModel = "list_folder", Tier.READ_ONLY, PathIn
    description = "List the files and folders in a folder."

    def paths(self, inp):
        return [(inp.path, AccessMode.READ)]

    def run(self, inp):
        p = Path(inp.path)
        if not p.is_dir():
            return ToolResult(ok=False, error="Not a folder.")
        items = []
        for e in sorted(os.scandir(p), key=lambda e: e.name.lower())[:100]:
            try:
                items.append({"name": e.name, "dir": e.is_dir(follow_symlinks=False),
                              "size": 0 if e.is_dir() else e.stat().st_size})
            except OSError:
                continue
        return ToolResult(ok=True, data={"path": str(p), "items": items})


class ReadTextFile(Tool):
    name, tier, InputModel = "read_text_file", Tier.READ_ONLY, ReadIn
    description = "Read the start of a text file."

    def paths(self, inp):
        return [(inp.path, AccessMode.READ)]

    def run(self, inp):
        p = Path(inp.path)
        if not p.is_file():
            return ToolResult(ok=False, error="Not a file.")
        with open(p, "rb") as f:
            raw = f.read(inp.max_bytes)
        if b"\x00" in raw:
            return ToolResult(ok=False, error="Looks like a binary file.")
        return ToolResult(ok=True, data={"path": str(p), "text": raw.decode("utf-8", "replace"),
                                         "truncated": p.stat().st_size > inp.max_bytes})


class FindFiles(Tool):
    name, tier, InputModel = "find_files", Tier.READ_ONLY, FindIn
    description = "Find files by name pattern under a folder (max 50 results)."

    def __init__(self, guard: PathGuard, max_results: int = 50, max_visited: int = 20_000) -> None:
        self._guard, self._max, self._visited = guard, max_results, max_visited

    def paths(self, inp):
        return [(inp.root, AccessMode.READ)]

    @staticmethod
    def _reparse(e: os.DirEntry) -> bool:
        try:
            return e.is_symlink() or bool(e.stat(follow_symlinks=False).st_file_attributes & 0x400)
        except (OSError, AttributeError):
            return True

    def run(self, inp):
        found, seen, stack = [], 0, [inp.root]
        pat = inp.pattern.lower()
        while stack and len(found) < self._max and seen < self._visited:
            d = stack.pop()
            try:
                entries = list(os.scandir(d))
            except OSError:
                continue
            for e in entries:
                seen += 1
                if self._reparse(e):
                    continue
                if e.is_dir(follow_symlinks=False):
                    if self._guard.check(e.path, AccessMode.READ, purpose="find_files").outcome != Outcome.DENY:
                        stack.append(e.path)
                elif fnmatch.fnmatch(e.name.lower(), pat):
                    found.append(e.path)
                    if len(found) >= self._max:
                        break
        return ToolResult(ok=True, data={"matches": found, "capped": len(found) >= self._max or seen >= self._visited})


class SystemStatus(Tool):
    name, tier, InputModel = "system_status", Tier.READ_ONLY, Empty
    description = "CPU, memory and disk space."

    def run(self, inp):
        vm = psutil.virtual_memory()
        disks = {}
        for d in ("C:\\", "D:\\"):
            try:
                disks[d] = round(psutil.disk_usage(d).free / 1e9, 1)
            except OSError:
                pass
        return ToolResult(ok=True, data={"cpu_percent": psutil.cpu_percent(0.2),
                                         "ram_used_gb": round(vm.used / 1e9, 1),
                                         "ram_total_gb": round(vm.total / 1e9, 1), "free_gb": disks})
