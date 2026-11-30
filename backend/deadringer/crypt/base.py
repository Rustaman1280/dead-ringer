"""The Crypt interface: run one implementation (legacy or port) on a bundle of input files."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from deadringer.crypt.sandbox import Isolation

Files = Mapping[str, bytes]


class CryptError(Exception):
    """A Crypt could not produce an output."""


class CompileError(CryptError):
    def __init__(self, message: str, log: str):
        super().__init__(f"{message}\n{log.strip()[:2000]}" if log else message)
        self.log = log


class RunFailed(CryptError):
    """The program ended abnormally (non-zero exit, i.e. an abend)."""

    def __init__(self, returncode: int, stderr: str, stdout: str = ""):
        super().__init__(f"program exited with code {returncode}: {stderr.strip()[-500:]}")
        self.returncode = returncode
        self.stderr = stderr
        self.stdout = stdout


class RunTimedOut(CryptError):
    pass


@dataclass(frozen=True)
class RunResult:
    outputs: dict[str, bytes]
    stdout: str
    duration_s: float
    isolation: Isolation
    extra: dict[str, str] = field(default_factory=dict)

    @property
    def output(self) -> bytes:
        """The only (or first) output file, for single-output programs."""
        return next(iter(self.outputs.values()), b"")


@runtime_checkable
class Crypt(Protocol):
    """Maps named input files to named output files."""

    name: str
    output_names: tuple[str, ...]

    def run(self, inputs: Files) -> RunResult: ...
