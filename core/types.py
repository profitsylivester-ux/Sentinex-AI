"""Shared, typed contracts passed between Sentinex modules (see ARCHITECTURE.md §4)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum, IntEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def _new_id() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Origin(str, Enum):
    LOCAL_UI = "local_ui"
    VOICE = "voice"
    REMOTE = "remote"
    SYSTEM = "system"


class Tier(IntEnum):
    READ_ONLY = 1
    LOW_RISK = 2
    CONFIRM = 3
    PRIVILEGED = 4


class Outcome(str, Enum):
    ALLOW = "allow"
    CONFIRM = "confirm"
    DENY = "deny"


class AccessMode(str, Enum):
    READ = "read"
    WRITE = "write"


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class UserRequest(_Frozen):
    id: str = Field(default_factory=_new_id)
    text: str = Field(min_length=1, max_length=8000)
    origin: Origin
    language: str = "en"
    ts: datetime = Field(default_factory=_now)
    stt_logprob: float | None = None      # voice only: average log-probability of the transcript (None = unknown)
    stt_no_speech: float | None = None    # voice only: probability that the audio was not speech


class ActionRequest(_Frozen):
    id: str = Field(default_factory=_new_id)
    tool: str = Field(min_length=1, max_length=100)
    args: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""
    origin: Origin
    plan_id: str | None = None


class Decision(_Frozen):
    outcome: Outcome
    tier: Tier
    rule_id: str
    explanation: str


class ToolResult(_Frozen):
    ok: bool
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    verified: bool = False


class Event(_Frozen):
    model_config = ConfigDict(frozen=True, extra="forbid", arbitrary_types_allowed=True)

    topic: str = Field(min_length=1)
    payload: Any = None
    source_module: str = "unknown"
    ts: datetime = Field(default_factory=_now)
