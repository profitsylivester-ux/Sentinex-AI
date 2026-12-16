"""Chooses a provider. Private tasks only ever use local providers."""

from __future__ import annotations

from dataclasses import dataclass

from ai.provider import Provider, ProviderError


@dataclass(frozen=True)
class TaskProfile:
    private: bool = True
    complexity: str = "simple"  # reserved for later providers


class Router:
    def __init__(self, providers: list[Provider]) -> None:
        self._providers = providers

    def choose(self, task: TaskProfile) -> Provider:
        for p in self._providers:
            if task.private and not p.local:
                continue
            if p.available():
                return p
        raise ProviderError("no suitable model is available" + (" (private: local only)" if task.private else ""))
