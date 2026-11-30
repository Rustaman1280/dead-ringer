"""Witness: differential property-based testing that produces a Verdict."""

from deadringer.witness.contract import Case, Contract, FileSpec, Records
from deadringer.witness.engine import (
    Counterexample,
    FieldStat,
    Mismatch,
    Outcome,
    Verdict,
    compare,
    verify,
)

__all__ = [
    "Case",
    "Contract",
    "Counterexample",
    "FieldStat",
    "FileSpec",
    "Mismatch",
    "Outcome",
    "Records",
    "Verdict",
    "compare",
    "verify",
]
