"""CommandCrypt: run any command (for example a generated Python 3 port) on the same input
files and under the same sandbox as the legacy program.

Contract for the command: input files are in the working directory under their logical
names (e.g. `TCATBALF`); it writes each output file there under its logical name.
`RINGER_INPUTS` / `RINGER_OUTPUTS` list the names, comma separated.
"""

from __future__ import annotations

import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from deadringer.crypt.base import Files, RunFailed, RunResult, RunTimedOut
from deadringer.crypt.sandbox import SandboxTimeout, run_sandboxed


def _safe_name(name: str) -> str:
    if not name or "/" in name or name.startswith(".") or "\0" in name:
        raise ValueError(f"invalid logical file name {name!r}")
    return name


class CommandCrypt:
    def __init__(
        self,
        name: str,
        argv: Sequence[str],
        *,
        outputs: Sequence[str] = ("OUTFILE",),
        env: Mapping[str, str] | None = None,
        timeout_s: float = 10.0,
        memory_mb: int = 512,
        files: Mapping[str, bytes] | None = None,
    ):
        self.name = name
        self.argv = list(argv)
        self.output_names = tuple(_safe_name(o) for o in outputs)
        self.env = dict(env or {})
        self.timeout_s = timeout_s
        self.memory_mb = memory_mb
        self.files = dict(files or {})  # extra files placed in the work dir (e.g. port source)

    def run(self, inputs: Files) -> RunResult:
        with tempfile.TemporaryDirectory(prefix="crypt-") as tmp:
            work = Path(tmp)
            for fname, data in self.files.items():
                (work / _safe_name(fname)).write_bytes(data)
            for fname, data in inputs.items():
                (work / _safe_name(fname)).write_bytes(data)
            env = {
                **self.env,
                "RINGER_INPUTS": ",".join(inputs),
                "RINGER_OUTPUTS": ",".join(self.output_names),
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
                raise RunFailed(res.returncode, res.stderr, res.stdout)
            outputs = {
                o: (work / o).read_bytes() if (work / o).exists() else b""
                for o in self.output_names
            }
            return RunResult(
                outputs=outputs,
                stdout=res.stdout,
                duration_s=res.duration_s,
                isolation=res.isolation,
            )
