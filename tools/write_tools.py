"""Tier 2-3 tools: create files and folders, open allowlisted apps. No delete, no shell."""

from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, Field

from core.tools import Tool
from core.types import AccessMode, Tier, ToolResult


class WriteIn(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    content: str = Field(max_length=20_000)
    overwrite: bool = False


class FolderIn(BaseModel):
    path: str = Field(min_length=1, max_length=500)


class AppIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)


class WriteTextFile(Tool):
    name, tier, InputModel = "write_text_file", Tier.LOW_RISK, WriteIn
    description = "Create a text file (or replace one, after confirmation and a backup)."

    def __init__(self, backup_dir: str | Path) -> None:
        self._backups = Path(backup_dir)

    def paths(self, inp):
        return [(inp.path, AccessMode.WRITE)]

    def tier_for(self, inp):
        return Tier.CONFIRM if inp.overwrite and Path(inp.path).exists() else self.tier

    def run(self, inp):
        p = Path(inp.path)
        if not p.parent.is_dir():
            return ToolResult(ok=False, error="The folder does not exist.")
        if p.exists():
            if not inp.overwrite:
                return ToolResult(ok=False, error="That file already exists. Ask me to replace it to overwrite.")
            if not p.is_file():
                return ToolResult(ok=False, error="That path is not a file.")
            self._backups.mkdir(parents=True, exist_ok=True)
            bak = self._backups / f"{datetime.now():%Y%m%d-%H%M%S}_{p.name}"
            shutil.copy2(p, bak)
        tmp = p.with_name(p.name + ".sentinex-tmp")
        tmp.write_text(inp.content, encoding="utf-8", newline="")
        os.replace(tmp, p)
        return ToolResult(ok=True, data={"path": str(p), "chars": len(inp.content),
                                         "backup": str(bak) if "bak" in locals() else None})

    def verify(self, inp, result):
        try:
            return Path(inp.path).read_text(encoding="utf-8") == inp.content
        except OSError:
            return False


class MakeFolder(Tool):
    name, tier, InputModel = "make_folder", Tier.LOW_RISK, FolderIn
    description = "Create a folder."

    def paths(self, inp):
        return [(inp.path, AccessMode.WRITE)]

    def run(self, inp):
        p = Path(inp.path)
        if p.exists():
            return ToolResult(ok=False, error="That already exists.")
        p.mkdir(parents=True)
        return ToolResult(ok=True, data={"path": str(p)})

    def verify(self, inp, result):
        return Path(inp.path).is_dir()


APPS = {"notepad": "notepad.exe", "calculator": "calc.exe", "calc": "calc.exe",
        "paint": "mspaint.exe", "explorer": "explorer.exe"}


class OpenApp(Tool):
    name, tier, InputModel = "open_app", Tier.LOW_RISK, AppIn
    description = "Open Notepad, Calculator, Paint or File Explorer."

    def __init__(self, launcher: Callable[[list[str]], object] | None = None) -> None:
        self._launch = launcher or (lambda argv: subprocess.Popen(argv, shell=False))

    def run(self, inp):
        exe = APPS.get(inp.name.strip().lower())
        if not exe:
            return ToolResult(ok=False, error=f"I can only open: {', '.join(sorted(set(APPS)))}.")
        self._launch([exe])
        return ToolResult(ok=True, data={"app": exe})
