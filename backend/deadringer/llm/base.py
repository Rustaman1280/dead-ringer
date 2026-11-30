"""LLM provider interface. Every model call in Dead Ringer goes through `LLMProvider`."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


class LLMError(Exception):
    """The provider failed or is unavailable (network, auth, cache miss in replay mode)."""


@runtime_checkable
class LLMProvider(Protocol):
    name: str  # e.g. "bedrock:amazon.nova-pro-v1:0"; part of the cache key

    def complete(self, system: str, prompt: str, *, max_tokens: int = 8000) -> str: ...
