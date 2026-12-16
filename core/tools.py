"""Tool base class and registry. Tools take a typed input model and return a ToolResult."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

from pydantic import BaseModel

from core.types import AccessMode, Tier, ToolResult


class Tool(ABC):
    name: ClassVar[str]
    tier: ClassVar[Tier]
    InputModel: ClassVar[type[BaseModel]]
    description: ClassVar[str] = ""

    def paths(self, inp: BaseModel) -> list[tuple[str, AccessMode]]:
        """Every filesystem path this call will touch, with the access mode.
        The policy engine checks each one. Tools that touch files must override."""
        return []

    def urls(self, inp: BaseModel) -> list[str]:
        """Every web address this call will contact; the policy engine checks each one."""
        return []

    def tier_for(self, inp: BaseModel) -> Tier:
        """Tier of this specific call; a tool may raise it (for example an overwrite)."""
        return self.tier

    @abstractmethod
    def run(self, inp: BaseModel) -> ToolResult: ...

    def verify(self, inp: BaseModel, result: ToolResult) -> bool:
        return result.ok


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools)
