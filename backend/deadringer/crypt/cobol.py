"""CobolCrypt: compile a COBOL program with GnuCOBOL once, then run it per input file.

File convention: the program opens its input and output through ASSIGN names (for example
`SELECT IN-FILE ASSIGN TO "INFILE"`). The Crypt writes the input bytes to a file with that
name inside a fresh temp directory, runs the binary there, and returns the output file.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from pathlib import Path

from deadringer.crypt.base import CompileError, RunFailed, RunResult, RunTimedOut
from deadringer.crypt.sandbox import SandboxTimeout, run_sandboxed

GNUCOBOL_HOME_ENV = "RINGER_GNUCOBOL_HOME"
CACHE_DIR_ENV = "RINGER_CACHE_DIR"


def gnucobol_env() -> dict[str, str]:
    """Environment for cobc and compiled programs.

    With RINGER_GNUCOBOL_HOME set (a user-local extraction of the Debian packages, see
    scripts/install-gnucobol-user.sh) the paths point there; otherwise cobc must be on PATH.
    """
    home = os.environ.get(GNUCOBOL_HOME_ENV)
    if not home:
        return {}
    usr = Path(home) / "usr"
    lib = usr / "lib" / "x86_64-linux-gnu"
    return {
        "PATH": f"{usr / 'bin'}:{os.environ.get('PATH', '/usr/bin:/bin')}",
        "LD_LIBRARY_PATH": str(lib),
        "COB_CONFIG_DIR": str(usr / "share" / "gnucobol" / "config"),
        "COB_COPY_DIR": str(usr / "share" / "gnucobol" / "copy"),
        "COB_CFLAGS": f"-I{usr / 'include'} -I{usr / 'include' / 'x86_64-linux-gnu'}",
        "COB_LDFLAGS": f"-L{lib}",
        "COB_LIBS": f"-L{lib} -lcob",
    }


def find_cobc() -> str | None:
    path = gnucobol_env().get("PATH", os.environ.get("PATH", ""))
    return shutil.which("cobc", path=path)


def cobc_version() -> str:
    cobc = find_cobc()
    if not cobc:
        raise CompileError("GnuCOBOL (cobc) not found", log="")
    env = {**os.environ, **gnucobol_env()}
    out = subprocess.run([cobc, "--version"], capture_output=True, text=True, env=env, check=False)
    return out.stdout.splitlines()[0] if out.stdout else "unknown"


def _cache_root() -> Path:
    root = Path(os.environ.get(CACHE_DIR_ENV, Path(tempfile.gettempdir()) / "dead-ringer-cache"))
    root.mkdir(parents=True, exist_ok=True)
    return root


class CobolCrypt:
    def __init__(
        self,
        source: Path,
        *,
        input_name: str = "INFILE",
        output_name: str = "OUTFILE",
        copy_dirs: Sequence[Path] = (),
        cobc_flags: Sequence[str] = (),
        timeout_s: float = 10.0,
        memory_mb: int = 512,
    ):
        self.source = Path(source).resolve()
        self.name = f"cobol:{self.source.stem}"
        self.input_name = input_name
        self.output_name = output_name
        self.copy_dirs = [Path(d).resolve() for d in copy_dirs]
        self.cobc_flags = list(cobc_flags)
        self.timeout_s = timeout_s
        self.memory_mb = memory_mb
        self._binary: Path | None = None

    # -- compile -------------------------------------------------------------

    def fingerprint(self) -> str:
        """Hash of everything that affects the binary: source, copybooks, flags, compiler."""
        h = hashlib.sha256()
        h.update(self.source.read_bytes())
        for d in self.copy_dirs:
            for f in sorted(d.glob("*")):
                if f.is_file():
                    h.update(f.name.encode())
                    h.update(f.read_bytes())
        h.update(" ".join(self.cobc_flags).encode())
        h.update(cobc_version().encode())
        return h.hexdigest()[:16]

    def compile(self) -> Path:
        if self._binary and self._binary.exists():
            return self._binary
        cobc = find_cobc()
        if not cobc:
            raise CompileError(
                "GnuCOBOL (cobc) not found; install gnucobol or set RINGER_GNUCOBOL_HOME", log=""
            )
        binary = _cache_root() / f"{self.source.stem}-{self.fingerprint()}"
        if not binary.exists():
            args = [cobc, "-x", "-o", str(binary.with_suffix(".tmp"))]
            for d in self.copy_dirs:
                args += ["-I", str(d)]
            args += [*self.cobc_flags, str(self.source)]
            env = {**os.environ, **gnucobol_env()}
            proc = subprocess.run(
                args, capture_output=True, text=True, env=env, timeout=120, check=False
            )
            if proc.returncode != 0:
                raise CompileError(f"cobc failed for {self.source.name}", log=proc.stderr)
            binary.with_suffix(".tmp").rename(binary)  # atomic: no half-written binaries
        self._binary = binary
        return binary

    # -- run -----------------------------------------------------------------

    def run(self, input_bytes: bytes) -> RunResult:
        binary = self.compile()
        with tempfile.TemporaryDirectory(prefix="crypt-") as tmp:
            work = Path(tmp)
            (work / self.input_name).write_bytes(input_bytes)
            env = gnucobol_env()
            env.pop("PATH", None)
            # GnuCOBOL maps ASSIGN names through DD_<name> env vars; pin both files to work/.
            env[f"DD_{self.input_name}"] = str(work / self.input_name)
            env[f"DD_{self.output_name}"] = str(work / self.output_name)
            try:
                res = run_sandboxed(
                    [str(binary)],
                    cwd=work,
                    env=env,
                    timeout_s=self.timeout_s,
                    memory_mb=self.memory_mb,
                )
            except SandboxTimeout as exc:
                raise RunTimedOut(str(exc)) from exc
            if res.returncode != 0:
                raise RunFailed(res.returncode, res.stderr or res.stdout)
            out_path = work / self.output_name
            output = out_path.read_bytes() if out_path.exists() else b""
            return RunResult(
                output=output,
                stdout=res.stdout,
                duration_s=res.duration_s,
                isolation=res.isolation,
            )
