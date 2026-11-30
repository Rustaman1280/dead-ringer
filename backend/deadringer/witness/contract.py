"""Contracts: which files go in and come out of a corpse, and how to generate inputs."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from hypothesis import strategies as st

from deadringer.anatomy import Schema, Value, decode_file, encode_file
from deadringer.anatomy.codec import Framing
from deadringer.anatomy.strategies import record_strategy

Records = list[dict[str, Value]]
Case = dict[str, Records]  # logical file name -> records


@dataclass(frozen=True)
class FileSpec:
    name: str
    schema: Schema
    framing: Framing = "line"
    # Sort records by these fields before encoding (canonical order, e.g. indexed file dumps).
    sort_by: tuple[str, ...] = ()
    max_records: int = 6

    def encode(self, records: Records) -> bytes:
        if self.sort_by:
            records = sorted(records, key=lambda r: tuple(r[k] for k in self.sort_by))
        return encode_file(self.schema, records, self.framing)

    def decode(self, data: bytes) -> Records:
        return decode_file(self.schema, data, self.framing)


@dataclass(frozen=True)
class Contract:
    name: str
    inputs: tuple[FileSpec, ...]
    outputs: tuple[FileSpec, ...]
    # Strategy producing a Case. Defaults to independent random records per input file.
    case_strategy: st.SearchStrategy[Case] | None = None
    compare_stdout: bool = False
    # When False, "both abended" counts as equal regardless of the exit status.
    strict_abend_codes: bool = False
    # Optional normalisation of decoded outputs before comparison (rarely needed).
    normalise: Callable[[str, Records], Records] | None = None
    description: str = ""
    notes: Sequence[str] = field(default_factory=tuple)

    def strategy(self) -> st.SearchStrategy[Case]:
        if self.case_strategy is not None:
            return self.case_strategy
        return st.fixed_dictionaries(
            {
                f.name: st.lists(record_strategy(f.schema), max_size=f.max_records)
                for f in self.inputs
            }
        )

    def encode(self, case: Mapping[str, Records]) -> dict[str, bytes]:
        return {f.name: f.encode(case.get(f.name, [])) for f in self.inputs}

    def output(self, name: str) -> FileSpec:
        for f in self.outputs:
            if f.name == name:
                return f
        raise KeyError(name)
