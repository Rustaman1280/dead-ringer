"""CommandCrypt: run any command (for example a generated Python 3 port) with the same
input/output-file convention and the same sandbox as the legacy program."""

from __future__ import annotations

import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from deadringer.crypt.base import RunFailed, RunResult, RunTimedOut
from deadringer.crypt.sandbox import SandboxTimeout, run_sandboxed


class CommandCrypt:
    def __init__(
        self,
        name: str,
        argv: Sequence[str],
        *,
        input_name: str = "INFILE",
        output_name: str = "OUTFILE",
        env: Mapping[str, str] | None = None,
        timeout_s: float = 10.0,
        memory_mb: int = 512,
    ):
        self.name = name
        self.argv = list(argv)
        self.input_name = input_name
        self.output_name = output_name
        self.env = dict(env or {})
        self.timeout_s = timeout_s
        self.memory_mb = memory_mb

    def run(self, input_bytes: bytes) -> RunResult:
        with tempfile.TemporaryDirectory(prefix="crypt-") as tmp:
            work = Path(tmp)
            (work / self.input_name).write_bytes(input_bytes)
            env = {
                **self.env,
                "RINGER_INPUT": str(work / self.input_name),
                "RINGER_OUTPUT": str(work / self.output_name),
            }
            try:
                res = run_sandboxed(
                    self.argv,
                    cwd=work,
                    env=env,
                    timeout_s=self.timeout_s,
                    memory_mb=self.memory_mb,
                )
            except SandboxTimeout as exc:
                raise RunTimedOut(str(exc)) from exc
            if res.returncode != 0:
                raise RunFailed(res.returncode, res.stderr or res.stdout)
            out = work / self.output_name
            return RunResult(
                output=out.read_bytes() if out.exists() else b"",
                stdout=res.stdout,
                duration_s=res.duration_s,
                isolation=res.isolation,
            )
