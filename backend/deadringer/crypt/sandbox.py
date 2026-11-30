"""Run untrusted code (legacy programs, generated ports) in a constrained subprocess.

Limits applied to every run:
- wall-clock timeout; the whole process group is killed when it expires
- address-space, CPU-time, file-size and open-file limits (setrlimit)
- a minimal environment (no inherited secrets such as AWS credentials)
- an isolated working directory chosen by the caller
- no network, via an unprivileged network namespace (`unshare -rn`) when the kernel allows it.

Docker's default seccomp profile blocks `unshare`, so inside the container network isolation
is unavailable. Results report which isolation was used so a Verdict never overstates it.
"""

from __future__ import annotations

import functools
import os
import resource
import shutil
import signal
import subprocess
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Isolation = Literal["netns", "none"]

DEFAULT_TIMEOUT_S = 10.0
DEFAULT_MEMORY_MB = 512
MAX_FILE_MB = 64
MAX_CAPTURE_BYTES = 1 << 20  # keep at most 1 MiB of stdout/stderr

# Variables a legacy runtime may legitimately need. Everything else is dropped.
_PASSTHROUGH_ENV = ("PATH", "LANG", "LC_ALL", "TZ")


class SandboxError(Exception):
    """Base class for sandbox failures."""


class SandboxTimeout(SandboxError):
    def __init__(self, timeout_s: float):
        super().__init__(f"process exceeded the {timeout_s:g}s timeout and was killed")
        self.timeout_s = timeout_s


@dataclass(frozen=True)
class SandboxResult:
    returncode: int
    stdout: str
    stderr: str
    duration_s: float
    isolation: Isolation


@functools.cache
def network_isolation_available() -> bool:
    """True if this host can create an unprivileged network namespace."""
    unshare = shutil.which("unshare")
    if not unshare:
        return False
    try:
        probe = subprocess.run(
            [unshare, "-rn", "true"], capture_output=True, timeout=5, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return probe.returncode == 0


def _limits(memory_mb: int, cpu_s: int):
    def apply() -> None:
        mem = memory_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_s, cpu_s))
        fsize = MAX_FILE_MB * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_FSIZE, (fsize, fsize))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    return apply


def _decode(data: bytes) -> str:
    return data[:MAX_CAPTURE_BYTES].decode("utf-8", errors="replace")


def run_sandboxed(
    argv: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str] | None = None,
    stdin: bytes = b"",
    timeout_s: float = DEFAULT_TIMEOUT_S,
    memory_mb: int = DEFAULT_MEMORY_MB,
    require_network_isolation: bool = False,
) -> SandboxResult:
    """Run `argv` in `cwd` under the limits described in the module docstring."""
    isolated = network_isolation_available()
    if require_network_isolation and not isolated:
        raise SandboxError("network isolation was required but is unavailable on this host")

    full_env = {k: os.environ[k] for k in _PASSTHROUGH_ENV if k in os.environ}
    full_env.update(env or {})

    command = list(argv)
    if isolated:
        command = [shutil.which("unshare") or "unshare", "-rn", *command]

    started = time.monotonic()
    proc = subprocess.Popen(
        command,
        cwd=cwd,
        env=full_env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,  # own process group, so we can kill children too
        preexec_fn=_limits(memory_mb, cpu_s=max(1, int(timeout_s) + 1)),
    )
    try:
        out, err = proc.communicate(stdin, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        raise SandboxTimeout(timeout_s) from None

    return SandboxResult(
        returncode=proc.returncode,
        stdout=_decode(out),
        stderr=_decode(err),
        duration_s=time.monotonic() - started,
        isolation="netns" if isolated else "none",
    )
