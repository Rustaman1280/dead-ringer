"""LLM access for the Archaeologist and the Exorcist."""

from __future__ import annotations

import os
from pathlib import Path

from deadringer.llm.base import LLMError, LLMProvider
from deadringer.llm.providers import (
    BedrockProvider,
    CachedProvider,
    FakeProvider,
    KiroCliProvider,
)

DEFAULT_BEDROCK_MODEL = "amazon.nova-pro-v1:0"


def provider_from_env(cache_dir: Path, kind: str | None = None) -> CachedProvider:
    """Build the provider chain from environment variables.

    RINGER_LLM = bedrock (default) | kiro-cli | replay
    RINGER_BEDROCK_MODEL_ID = Bedrock model or inference-profile id
    In public mode the caller passes RINGER_LLM=replay so the demo never calls a model.
    """
    kind = kind or os.environ.get("RINGER_LLM", "bedrock")
    if kind == "replay":
        return CachedProvider(cache_dir, None)
    if kind == "kiro-cli":
        return CachedProvider(cache_dir, KiroCliProvider(model=os.environ.get("RINGER_KIRO_MODEL")))
    if kind == "bedrock":
        model = os.environ.get("RINGER_BEDROCK_MODEL_ID", DEFAULT_BEDROCK_MODEL)
        return CachedProvider(cache_dir, BedrockProvider(model))
    raise LLMError(f"unknown RINGER_LLM={kind!r} (bedrock, kiro-cli, replay)")


__all__ = [
    "BedrockProvider",
    "CachedProvider",
    "FakeProvider",
    "KiroCliProvider",
    "LLMError",
    "LLMProvider",
    "provider_from_env",
]
