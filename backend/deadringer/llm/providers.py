"""Concrete providers: Amazon Bedrock, Kiro CLI (local), scripted fake, and a disk cache."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Callable, Iterable
from pathlib import Path

from deadringer.llm.base import LLMError, LLMProvider


class BedrockProvider:
    """Amazon Bedrock Converse API. Credentials come from the standard AWS chain (env vars,
    profile or IAM role); nothing is read from code or logged."""

    def __init__(self, model_id: str, region: str | None = None, temperature: float = 0.0):
        self.model_id = model_id
        self.region = region or os.environ.get("AWS_REGION", "us-east-1")
        self.temperature = temperature
        self.name = f"bedrock:{model_id}"
        self._client = None

    def _bedrock(self):
        if self._client is None:
            try:
                import boto3
                from botocore.config import Config
            except ImportError as exc:  # pragma: no cover - dependency is declared
                raise LLMError("boto3 is not installed") from exc
            self._client = boto3.client(
                "bedrock-runtime",
                region_name=self.region,
                config=Config(read_timeout=300, retries={"max_attempts": 4, "mode": "adaptive"}),
            )
        return self._client

    def complete(self, system: str, prompt: str, *, max_tokens: int = 8000) -> str:
        try:
            resp = self._bedrock().converse(
                modelId=self.model_id,
                system=[{"text": system}],
                messages=[{"role": "user", "content": [{"text": prompt}]}],
                inferenceConfig={"maxTokens": max_tokens, "temperature": self.temperature},
            )
        except Exception as exc:  # botocore raises many types; surface them uniformly
            raise LLMError(f"Bedrock call failed: {type(exc).__name__}: {exc}") from exc
        parts = resp.get("output", {}).get("message", {}).get("content", [])
        text = "".join(p.get("text", "") for p in parts)
        if not text:
            raise LLMError(f"Bedrock returned no text (stopReason={resp.get('stopReason')})")
        return text


_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


class KiroCliProvider:
    """Use a logged-in Kiro CLI (`kiro-cli chat --no-interactive`) as the model, with no tools.

    Local development only: it uses the developer's own Kiro session and credits.
    """

    def __init__(self, binary: str = "kiro-cli", model: str | None = None, timeout_s: float = 600):
        self.binary = binary
        self.model = model
        self.timeout_s = timeout_s
        self.name = f"kiro-cli:{model or 'default'}"

    def complete(self, system: str, prompt: str, *, max_tokens: int = 8000) -> str:
        exe = shutil.which(self.binary)
        if not exe:
            raise LLMError("kiro-cli not found on PATH")
        args = [exe, "chat", "--no-interactive", "--trust-tools="]
        if self.model:
            args += ["--model", self.model]
        args.append(f"{system}\n\n---\n\n{prompt}")
        try:
            proc = subprocess.run(
                args, capture_output=True, text=True, timeout=self.timeout_s, check=False
            )
        except subprocess.TimeoutExpired as exc:
            raise LLMError("kiro-cli timed out") from exc
        if proc.returncode != 0:
            raise LLMError(f"kiro-cli failed: {proc.stderr.strip()[:500]}")
        return _ANSI.sub("", proc.stdout).strip()


class FakeProvider:
    """Scripted responses for tests. `responses` may be strings or callables(system, prompt)."""

    def __init__(self, responses: Iterable[str | Callable[[str, str], str]], name: str = "fake"):
        self._responses = list(responses)
        self.name = name
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, prompt: str, *, max_tokens: int = 8000) -> str:
        self.calls.append((system, prompt))
        if not self._responses:
            raise LLMError("FakeProvider ran out of responses")
        r = self._responses.pop(0)
        return r(system, prompt) if callable(r) else r


class CachedProvider:
    """Disk cache in front of a provider. Key: provider name + system + prompt.

    With `inner=None` it is replay-only (the public demo): a cache miss is an error and no
    model is ever called.
    """

    def __init__(self, cache_dir: Path, inner: LLMProvider | None, *, name: str | None = None):
        self.cache_dir = Path(cache_dir)
        self.inner = inner
        self.name = name or (inner.name if inner else "replay")
        self.hits = 0
        self.misses = 0

    def key(self, system: str, prompt: str) -> str:
        # The provider is recorded in the entry but not part of the key, so a cache recorded
        # with Bedrock (or Kiro CLI) replays in the public demo without any provider at all.
        h = hashlib.sha256()
        for part in (system, prompt):
            h.update(part.encode())
            h.update(b"\0")
        return h.hexdigest()[:32]

    def complete(self, system: str, prompt: str, *, max_tokens: int = 8000) -> str:
        path = self.cache_dir / f"{self.key(system, prompt)}.json"
        if path.exists():
            self.hits += 1
            return json.loads(path.read_text())["response"]
        self.misses += 1
        if self.inner is None:
            raise LLMError("no cached response for this prompt (replay-only mode)")
        response = self.inner.complete(system, prompt, max_tokens=max_tokens)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        entry = {
            "provider": self.inner.name,
            "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "prompt_chars": len(prompt),
            "response": response,
        }
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(entry, indent=1))
        tmp.replace(path)
        return response
