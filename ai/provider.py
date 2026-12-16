"""Provider interface for language models. Only local providers exist in Phase 3."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Message:
    role: str  # system | user | assistant
    content: str


@dataclass(frozen=True)
class Completion:
    text: str
    tokens_in: int = 0
    tokens_out: int = 0
    provider: str = ""
    model: str = ""


class ProviderError(RuntimeError):
    pass


class Provider(ABC):
    name = "provider"
    local = True

    @abstractmethod
    def available(self) -> bool: ...

    @abstractmethod
    def complete(self, messages: list[Message], *, max_tokens: int = 400,
                 temperature: float = 0.4) -> Completion: ...


@dataclass
class FakeProvider(Provider):
    reply: str = "ok"
    is_up: bool = True
    fail: bool = False
    name: str = "fake"
    local: bool = True
    calls: list = field(default_factory=list)

    def available(self) -> bool:
        return self.is_up

    def complete(self, messages, *, max_tokens=400, temperature=0.4):
        self.calls.append(messages)
        if self.fail:
            raise ProviderError("fake failure")
        return Completion(self.reply, sum(len(m.content) // 4 for m in messages), len(self.reply) // 4,
                          self.name, "fake-1")
