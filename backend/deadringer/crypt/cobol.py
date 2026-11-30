"""CobolCrypt: compile COBOL with GnuCOBOL once, then run it on bundles of input files.

File convention: programs open files through ASSIGN names (`SELECT X ASSIGN TO ACCTFILE`).
GnuCOBOL resolves those through `DD_<name>` environment variables, so every logical file is
pinned to a fresh temporary directory per run.

Indexed (VSAM-style) files: Dead Ringer exchanges data as LINE SEQUENTIAL dumps. For files
declared as `IndexedFile`, the Crypt builds the real indexed file with a generated loader
program before the run and dumps it back (in primary-key order) afterwards. The legacy
program itself keeps its original `ORGANIZATION IS INDEXED` code.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from deadringer.crypt.base import CompileError, Files, RunFailed, RunResult, RunTimedOut
from deadringer.crypt.sandbox import SandboxTimeout, run_sandboxed

GNUCOBOL_HOME_ENV = "RINGER_GNUCOBOL_HOME"
CACHE_DIR_ENV = "RINGER_CACHE_DIR"

# Deterministic clock: FUNCTION CURRENT-DATE returns this unless a corpse overrides it.
DEFAULT_CLOCK = "2026103100000000+0000"


def gnucobol_env() -> dict[str, str]:
    """Environment for cobc and compiled programs.

    With RINGER_GNUCOBOL_HOME set (a user-local extraction of the Debian packages, see
    scripts/install-gnucobol-user.sh) the paths point there; otherwise cobc must be on PATH.
    """
    home = os.environ.get(GNUCOBOL_HOME_ENV)
    if not home:
        user_local = Path.home() / ".local" / "opt" / "gnucobol"
        local_cobc = user_local / "usr" / "bin" / "cobc"
        on_path = shutil.which("cobc")
        if not local_cobc.exists() or (on_path and Path(on_path) != local_cobc):
            return {}  # a system GnuCOBOL (Docker, CI) needs no extra environment
        home = str(user_local)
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


def compile_cobol(
    sources: Sequence[Path],
    *,
    copy_dirs: Sequence[Path] = (),
    flags: Sequence[str] = (),
    label: str = "program",
) -> Path:
    """Compile `sources` (main program first) into a cached executable and return its path.

    The cache key covers sources, copybooks, flags and the compiler version, so any change
    produces a new binary.
    """
    cobc = find_cobc()
    if not cobc:
        raise CompileError(
            "GnuCOBOL (cobc) not found; install gnucobol3 or set RINGER_GNUCOBOL_HOME", log=""
        )
    h = hashlib.sha256()
    for s in sources:
        h.update(Path(s).read_bytes())
    for d in copy_dirs:
        for f in sorted(Path(d).glob("*")):
            if f.is_file():
                h.update(f.name.encode())
                h.update(f.read_bytes())
    h.update("\0".join(flags).encode())
    h.update(cobc_version().encode())
    binary = _cache_root() / f"{label}-{h.hexdigest()[:16]}"
    if binary.exists():
        return binary

    tmp_out = binary.with_name(f"{binary.name}.{os.getpid()}.tmp")
    args = [cobc, "-x", "-o", str(tmp_out)]
    for d in copy_dirs:
        args += ["-I", str(d)]
    args += [*flags, *map(str, sources)]
    env = {**os.environ, **gnucobol_env()}
    proc = subprocess.run(args, capture_output=True, text=True, env=env, timeout=180, check=False)
    if proc.returncode != 0:
        names = ", ".join(Path(s).name for s in sources)
        raise CompileError(f"cobc failed for {names}", log=proc.stderr)
    tmp_out.rename(binary)  # atomic: concurrent runs never see a half-written binary
    return binary


# --- indexed files ----------------------------------------------------------------------


@dataclass(frozen=True)
class Key:
    offset: int
    length: int
    duplicates: bool = False


@dataclass(frozen=True)
class IndexedFile:
    """Layout of an INDEXED file: record length, primary key and alternate keys."""

    record_length: int
    key: Key
    alternate_keys: tuple[Key, ...] = ()

    def fd_lines(self, n: int) -> str:
        keys = sorted(
            [(f"PK{n}", self.key), *[(f"AK{n}-{i}", k) for i, k in enumerate(self.alternate_keys)]],
            key=lambda kv: kv[1].offset,
        )
        lines, pos = [], 0
        for name, k in keys:
            if k.offset < pos:
                raise ValueError("overlapping keys are not supported")
            if k.offset > pos:
                lines.append(f"           05 FILLER PIC X({k.offset - pos}).")
            lines.append(f"           05 {name} PIC X({k.length}).")
            pos = k.offset + k.length
        if pos > self.record_length:
            raise ValueError("key extends past the record")
        if pos < self.record_length:
            lines.append(f"           05 FILLER PIC X({self.record_length - pos}).")
        return "\n".join(lines)

    def select_lines(self, n: int) -> str:
        alt = "".join(
            f"\n               ALTERNATE RECORD KEY IS AK{n}-{i}"
            + (" WITH DUPLICATES" if k.duplicates else "")
            for i, k in enumerate(self.alternate_keys)
        )
        return (
            f"           SELECT SQ{n} ASSIGN TO SEQDUMP{n}\n"
            f"               ORGANIZATION IS LINE SEQUENTIAL.\n"
            f"           SELECT IX{n} ASSIGN TO IDXFILE{n}\n"
            f"               ORGANIZATION IS INDEXED ACCESS MODE IS DYNAMIC\n"
            f"               RECORD KEY IS PK{n}{alt}\n"
            f"               FILE STATUS IS ST{n}."
        )


_LOAD_PARA = """       LOAD-{n}.
           MOVE "N" TO WS-EOF
           OPEN INPUT SQ{n} OUTPUT IX{n}
           IF ST{n} NOT = "00"
               DISPLAY "OPEN FAILED {n} " ST{n} UPON SYSERR
               MOVE 12 TO RETURN-CODE
               STOP RUN
           END-IF
           PERFORM UNTIL WS-EOF = "Y"
               READ SQ{n} AT END MOVE "Y" TO WS-EOF
                   NOT AT END
                       MOVE SQ{n}-REC TO IX{n}-REC
                       WRITE IX{n}-REC
                       IF ST{n} NOT = "00"
                           DISPLAY "DUPLICATE OR BAD KEY " ST{n}
                               UPON SYSERR
                           MOVE 12 TO RETURN-CODE
                           STOP RUN
                       END-IF
               END-READ
           END-PERFORM
           CLOSE SQ{n} IX{n}."""

_UNLOAD_PARA = """       UNLOAD-{n}.
           MOVE "N" TO WS-EOF
           OPEN INPUT IX{n} OUTPUT SQ{n}
           IF ST{n} NOT = "00"
               DISPLAY "OPEN FAILED {n} " ST{n} UPON SYSERR
               MOVE 12 TO RETURN-CODE
               STOP RUN
           END-IF
           PERFORM UNTIL WS-EOF = "Y"
               READ IX{n} NEXT AT END MOVE "Y" TO WS-EOF
                   NOT AT END
                       MOVE IX{n}-REC TO SQ{n}-REC
                       WRITE SQ{n}-REC
               END-READ
           END-PERFORM
           CLOSE SQ{n} IX{n}."""


def utility_source(specs: Sequence[IndexedFile], direction: str) -> str:
    """One COBOL program that loads (dump -> indexed) or unloads every given file, so a run
    costs one extra process instead of one per file. File n uses DD names SEQDUMPn and
    IDXFILEn."""
    para = _LOAD_PARA if direction == "load" else _UNLOAD_PARA
    selects = "\n".join(s.select_lines(n) for n, s in enumerate(specs, 1))
    fds = "\n".join(
        f"       FD  SQ{n}.\n       01  SQ{n}-REC PIC X({s.record_length}).\n"
        f"       FD  IX{n}.\n       01  IX{n}-REC.\n{s.fd_lines(n)}"
        for n, s in enumerate(specs, 1)
    )
    status = "\n".join(f"       01  ST{n} PIC XX." for n in range(1, len(specs) + 1))
    performs = "\n".join(
        f"           PERFORM {'LOAD' if direction == 'load' else 'UNLOAD'}-{n}"
        for n in range(1, len(specs) + 1)
    )
    paras = "\n".join(para.replace("{n}", str(n)) for n in range(1, len(specs) + 1))
    return f"""       IDENTIFICATION DIVISION.
       PROGRAM-ID. RINGERIX.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
{selects}
       DATA DIVISION.
       FILE SECTION.
{fds}
       WORKING-STORAGE SECTION.
{status}
       01  WS-EOF PIC X VALUE "N".
       PROCEDURE DIVISION.
       MAIN-PARA.
{performs}
           STOP RUN.
{paras}
"""


def _utility_binary(specs: Sequence[IndexedFile], direction: str) -> Path:
    src_dir = _cache_root() / "utility-src"
    src_dir.mkdir(exist_ok=True)
    text = utility_source(specs, direction)
    src = src_dir / f"{direction}-{hashlib.sha256(text.encode()).hexdigest()[:12]}.cbl"
    if not src.exists():
        src.write_text(text)
    return compile_cobol([src], label=f"ix{direction}")


# --- the crypt --------------------------------------------------------------------------


class CobolCrypt:
    def __init__(
        self,
        source: Path,
        *,
        extra_sources: Sequence[Path] = (),
        inputs: Sequence[str] = ("INFILE",),
        outputs: Sequence[str] = ("OUTFILE",),
        indexed: Mapping[str, IndexedFile] | None = None,
        copy_dirs: Sequence[Path] = (),
        cobc_flags: Sequence[str] = (),
        env: Mapping[str, str] | None = None,
        clock: str = DEFAULT_CLOCK,
        timeout_s: float = 10.0,
        memory_mb: int = 512,
        name: str | None = None,
    ):
        self.source = Path(source).resolve()
        self.extra_sources = [Path(s).resolve() for s in extra_sources]
        self.name = name or f"cobol:{self.source.stem}"
        self.input_names = tuple(inputs)
        self.output_names = tuple(outputs)
        self.indexed = dict(indexed or {})
        self.copy_dirs = [Path(d).resolve() for d in copy_dirs]
        self.cobc_flags = list(cobc_flags)
        self.env = dict(env or {})
        self.clock = clock
        self.timeout_s = timeout_s
        self.memory_mb = memory_mb
        self._binary: Path | None = None

    def _indexed(self, names: Sequence[str]) -> list[str]:
        return [n for n in names if n in self.indexed]

    def compile(self) -> Path:
        if self._binary is None or not self._binary.exists():
            self._binary = compile_cobol(
                [self.source, *self.extra_sources],
                copy_dirs=self.copy_dirs,
                flags=self.cobc_flags,
                label=self.source.stem,
            )
            if loads := self._indexed(self.input_names):
                _utility_binary([self.indexed[n] for n in loads], "load")
            if unloads := self._indexed(self.output_names):
                _utility_binary([self.indexed[n] for n in unloads], "unload")
        return self._binary

    def _exec(self, argv: list[str], work: Path, env: dict[str, str]):
        try:
            res = run_sandboxed(
                argv, cwd=work, env=env, timeout_s=self.timeout_s, memory_mb=self.memory_mb
            )
        except SandboxTimeout as exc:
            raise RunTimedOut(str(exc)) from exc
        if res.returncode != 0:
            raise RunFailed(res.returncode, res.stderr, res.stdout)
        return res

    def _utility(self, names: list[str], direction: str, work: Path, env: dict, files: dict):
        """Run the bundled loader/unloader for `names` (one process for all files)."""
        binary = _utility_binary([self.indexed[n] for n in names], direction)
        dd: dict[str, str] = {}
        for i, name in enumerate(names, 1):
            suffix = "dump" if direction == "load" else "out.dump"
            dd[f"DD_SEQDUMP{i}"] = str(work / f"{name}.{suffix}")
            dd[f"DD_IDXFILE{i}"] = str(files[name])
        self._exec([str(binary)], work, {**env, **dd})

    def run(self, inputs: Files) -> RunResult:
        binary = self.compile()
        unknown = set(inputs) - set(self.input_names)
        if unknown:
            raise ValueError(f"unexpected input files: {sorted(unknown)}")
        base_env = gnucobol_env()
        base_env.pop("PATH", None)
        base_env["COB_CURRENT_DATE"] = self.clock
        with tempfile.TemporaryDirectory(prefix="crypt-") as tmp:
            work = Path(tmp)
            files = {n: work / n for n in {*self.input_names, *self.output_names}}

            loads = self._indexed(self.input_names)
            for fname in self.input_names:
                data = inputs.get(fname, b"")
                target = work / f"{fname}.dump" if fname in loads else files[fname]
                target.write_bytes(data)
            if loads:
                self._utility(loads, "load", work, base_env, files)

            env = {**base_env, **self.env, **{f"DD_{n}": str(p) for n, p in files.items()}}
            res = self._exec([str(binary)], work, env)

            unloads = [n for n in self._indexed(self.output_names) if files[n].exists()]
            if unloads:
                self._utility(unloads, "unload", work, base_env, files)
            outputs: dict[str, bytes] = {}
            for fname in self.output_names:
                if fname in unloads:
                    outputs[fname] = (work / f"{fname}.out.dump").read_bytes()
                else:
                    path = files[fname]
                    outputs[fname] = path.read_bytes() if path.exists() else b""
            return RunResult(
                outputs=outputs,
                stdout=res.stdout,
                duration_s=res.duration_s,
                isolation=res.isolation,
            )
