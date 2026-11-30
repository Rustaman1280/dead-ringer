"""Corpses: a curated legacy program plus everything needed to test it, described in
`corpse.toml`.

```toml
name = "interest"
title = "Monthly interest"
language = "cobol"

[legacy]
source = "src/INTEREST.cbl"         # main program
extra_sources = []                  # called subprograms, compiled into the same binary
copy_dirs = ["cpy"]
clock = "2026103100000000+0000"     # FUNCTION CURRENT-DATE (deterministic)
env = { PARM_DATE = "2026-10-31" }

[[inputs]]
name = "INFILE"                     # ASSIGN name
copybook = "cpy/LAYOUT.cpy"
record = "IN-REC"
max_records = 8
# indexed = { key = [0, 11], alternate = [[25, 11, false]] }   # INDEXED files

[[outputs]]
name = "OUTFILE"
copybook = "cpy/LAYOUT.cpy"
record = "OUT-REC"

[port]
python = "port/interest.py"         # default port, run with python3 in the same sandbox
```
"""

from __future__ import annotations

import sys
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from hypothesis import strategies as st

from deadringer.anatomy import Field, Schema, parse_copybook
from deadringer.crypt import CobolCrypt, CommandCrypt, Crypt
from deadringer.crypt.cobol import DEFAULT_CLOCK, IndexedFile, Key
from deadringer.crypt.python2 import python2_crypt
from deadringer.witness import Case, Contract, FileSpec


class CorpseError(ValueError):
    pass


@dataclass(frozen=True)
class FileDecl:
    name: str
    schema: Schema
    copybook: Path | None
    framing: str = "line"
    max_records: int = 6
    indexed: IndexedFile | None = None
    sort_by: tuple[str, ...] = ()


@dataclass
class Corpse:
    root: Path
    name: str
    title: str
    language: str
    summary: str
    source: Path
    extra_sources: list[Path]
    copy_dirs: list[Path]
    clock: str
    env: dict[str, str]
    inputs: list[FileDecl]
    outputs: list[FileDecl]
    port: Path | None
    cases: int = 200
    # Optional custom case strategy, provided by `strategy.py` next to corpse.toml.
    case_strategy: st.SearchStrategy[Case] | None = None
    notes: list[str] = field(default_factory=list)
    # The program being resurrected (may differ from `source`, which can be a driver).
    program: Path | None = None
    # How the program is run here (adapters), given to the agents as context.
    context: str = ""
    # Python 2 corpses: the harness that calls the legacy module (not part of the corpse).
    driver: Path | None = None
    origin: str = ""

    @property
    def program_source(self) -> Path:
        return self.program or self.source

    @property
    def cache_dir(self) -> Path:
        """Recorded LLM answers for this corpse (committed, replayed in the public demo)."""
        return self.root / "llm-cache"

    # -- crypts ------------------------------------------------------------------------

    def legacy_crypt(self, *, timeout_s: float = 10.0) -> Crypt:
        if self.language == "python2":
            if self.driver is None:
                raise CorpseError(f"{self.name}: python2 corpses need legacy.driver")
            return python2_crypt(
                self.source,
                self.driver,
                outputs=[f.name for f in self.outputs],
                env=self.env,
                timeout_s=timeout_s,
            )
        return CobolCrypt(
            self.source,
            extra_sources=self.extra_sources,
            inputs=[f.name for f in self.inputs],
            outputs=[f.name for f in self.outputs],
            indexed={f.name: f.indexed for f in [*self.inputs, *self.outputs] if f.indexed},
            copy_dirs=self.copy_dirs,
            env=self.env,
            clock=self.clock,
            timeout_s=timeout_s,
            name=f"cobol:{self.source.stem}",
        )

    def port_crypt(self, port: Path | None = None, *, timeout_s: float = 10.0) -> CommandCrypt:
        port = port or self.port
        if port is None:
            raise CorpseError(f"{self.name}: no port given")
        return python_port_crypt(
            port,
            outputs=[f.name for f in self.outputs],
            env={**self.env, "RINGER_CLOCK": self.clock},
            timeout_s=timeout_s,
        )

    def contract(self) -> Contract:
        def spec(d: FileDecl) -> FileSpec:
            return FileSpec(
                d.name, d.schema, framing=d.framing, sort_by=d.sort_by, max_records=d.max_records
            )

        return Contract(
            name=self.name,
            inputs=tuple(spec(d) for d in self.inputs),
            outputs=tuple(spec(d) for d in self.outputs),
            case_strategy=self.case_strategy,
            description=self.summary,
            notes=tuple(self.notes),
        )


def python_port_crypt(
    port: Path, *, outputs: list[str], env: dict[str, str] | None = None, timeout_s: float = 10.0
) -> CommandCrypt:
    """Run a Python 3 port file in the sandbox. The file is copied into the work dir."""
    source = Path(port).read_bytes()
    return CommandCrypt(
        f"python:{Path(port).stem}",
        [sys.executable, "-I", "-S", "port.py"],
        outputs=outputs,
        env=env,
        timeout_s=timeout_s,
        files={"port.py": source},
    )


def _key_fields(schema: Schema, key: Key) -> tuple[str, ...]:
    names = tuple(f.name for f in schema.fields if key.offset <= f.offset < key.offset + key.length)
    if not names:
        raise CorpseError(f"{schema.name}: key at {key.offset} covers no fields")
    return names


def _jsonl_decl(raw: dict) -> FileDecl:
    names = [f["name"] for f in raw["fields"]]
    fields = tuple(Field(name=n, kind="alnum", offset=0, length=0) for n in names)
    return FileDecl(
        name=raw["name"],
        schema=Schema(name=raw.get("record", raw["name"]), fields=fields, length=0),
        copybook=None,
        framing="jsonl",
        max_records=int(raw.get("max_records", 6)),
    )


def _file_decl(root: Path, raw: dict) -> FileDecl:
    if raw.get("format") == "jsonl":
        return _jsonl_decl(raw)
    try:
        copybook = root / raw["copybook"]
        schema = parse_copybook(copybook.read_text(encoding="latin-1"), record=raw.get("record"))
    except KeyError as exc:
        raise CorpseError(f"file entry is missing {exc}") from exc
    indexed = None
    sort_by: tuple[str, ...] = ()
    if ix := raw.get("indexed"):
        key = Key(*ix["key"])
        alternate = tuple(Key(*a) for a in ix.get("alternate", []))
        indexed = IndexedFile(schema.length, key, alternate)
        sort_by = _key_fields(schema, key)  # dumps of indexed files come in key order
    return FileDecl(
        name=raw["name"],
        schema=schema,
        copybook=copybook,
        framing=raw.get("framing", "line"),
        max_records=int(raw.get("max_records", 6)),
        indexed=indexed,
        sort_by=sort_by,
    )


def load_corpse(root: Path) -> Corpse:
    root = Path(root).resolve()
    manifest = root / "corpse.toml"
    if not manifest.exists():
        raise CorpseError(f"{root} has no corpse.toml")
    data = tomllib.loads(manifest.read_text())
    legacy = data.get("legacy", {})
    port = data.get("port", {}).get("python")
    corpse = Corpse(
        root=root,
        name=data["name"],
        title=data.get("title", data["name"]),
        language=data.get("language", "cobol"),
        summary=data.get("summary", ""),
        source=root / legacy["source"],
        extra_sources=[root / s for s in legacy.get("extra_sources", [])],
        copy_dirs=[root / d for d in legacy.get("copy_dirs", [])],
        clock=legacy.get("clock", DEFAULT_CLOCK),
        env={str(k): str(v) for k, v in legacy.get("env", {}).items()},
        inputs=[_file_decl(root, f) for f in data.get("inputs", [])],
        outputs=[_file_decl(root, f) for f in data.get("outputs", [])],
        port=root / port if port else None,
        cases=int(data.get("cases", 200)),
        notes=list(data.get("notes", [])),
        program=root / legacy["program"] if legacy.get("program") else None,
        context=legacy.get("context", "").strip(),
        driver=root / legacy["driver"] if legacy.get("driver") else None,
        origin=data.get("origin", ""),
    )
    strategy_file = root / "strategy.py"
    if strategy_file.exists():
        corpse.case_strategy = _load_strategy(strategy_file, corpse)
    return corpse


def _load_strategy(path: Path, corpse: Corpse) -> st.SearchStrategy[Case]:
    """`strategy.py` must define `build(corpse) -> SearchStrategy[Case]`.

    Only curated corpses in this repository ship a strategy.py; it is trusted code.
    """
    namespace: dict[str, object] = {"__name__": f"corpse_strategy_{corpse.name}"}
    exec(compile(path.read_text(), str(path), "exec"), namespace)  # noqa: S102 - trusted, curated
    build = namespace.get("build")
    if not callable(build):
        raise CorpseError(f"{path} must define build(corpse)")
    return build(corpse)  # type: ignore[no-any-return]


StrategyBuilder = Callable[[Corpse], st.SearchStrategy[Case]]

CORPSES_DIR_DEFAULT = Path(__file__).resolve().parents[2] / "corpses"


def list_corpses(base: Path = CORPSES_DIR_DEFAULT) -> list[Corpse]:
    return [load_corpse(p.parent) for p in sorted(Path(base).glob("*/corpse.toml"))]
