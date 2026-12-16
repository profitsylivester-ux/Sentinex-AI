"""Memory tools: remember (tier 2), recall (tier 1), forget (tier 3, always confirmed)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from core.tools import Tool
from core.types import Tier, ToolResult
from memory.store import MemoryStore, SecretRefused


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class QueryIn(BaseModel):
    query: str = Field(min_length=1, max_length=200)


class IdIn(BaseModel):
    note_id: int = Field(ge=1)


class Remember(Tool):
    name, tier, InputModel = "remember", Tier.LOW_RISK, NoteIn
    description = "Save a note you asked me to remember."

    def __init__(self, store: MemoryStore) -> None:
        self._s = store

    def run(self, inp):
        try:
            return ToolResult(ok=True, data={"id": self._s.add(inp.text)})
        except SecretRefused as e:
            return ToolResult(ok=False, error=str(e))
        except ValueError as e:
            return ToolResult(ok=False, error=str(e))

    def verify(self, inp, result):
        n = self._s.get(result.data["id"]) if result.ok else None
        return bool(n and n["text"] == inp.text.strip())


class Recall(Tool):
    name, tier, InputModel = "recall", Tier.READ_ONLY, QueryIn
    description = "Search saved notes."

    def __init__(self, store: MemoryStore) -> None:
        self._s = store

    def run(self, inp):
        return ToolResult(ok=True, data={"notes": self._s.search(inp.query)})


class Forget(Tool):
    name, tier, InputModel = "forget", Tier.CONFIRM, IdIn
    description = "Delete one saved note by its number."

    def __init__(self, store: MemoryStore) -> None:
        self._s = store

    def run(self, inp):
        if not self._s.delete(inp.note_id):
            return ToolResult(ok=False, error="No note with that number.")
        return ToolResult(ok=True, data={"id": inp.note_id})

    def verify(self, inp, result):
        return self._s.get(inp.note_id) is None
