"""The Crypt interface: run one implementation (legacy or port) on one input file."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from deadringer.crypt.sandbox import Isolation


class CryptError(Exception):
    """A Crypt could not produce an output."""


class CompileError(CryptError):
    def __init__(self, message: str, log: str):
        super().__init__(message)
        self.log = log


class RunFailed(CryptError):
    def __init__(self, returncode: int, stderr: str):
        super().__init__(f"program exited with code {returncode}: {stderr.strip()[:500]}")
        self.returncode = returncode
        self.stderr = stderr


class RunTimedOut(CryptError):
    pass


@dataclass(frozen=True)
class RunResult:
    output: bytes
    stdout: str
    duration_s: float
    isolation: Isolation


@runtime_checkable
class Crypt(Protocol):
    """Anything that maps an input file's bytes to an output file's bytes."""

    name: str

    def run(self, input_bytes: bytes) -> RunResult: ...
