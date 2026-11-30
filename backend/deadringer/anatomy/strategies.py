"""Hypothesis strategies that generate valid values for a Schema.

Numbers are deliberately biased toward the places COBOL ports break: zero, the PIC maximum
and minimum (overflow/truncation), values one unit from zero (rounding), and sign flips.
"""

from __future__ import annotations

from decimal import Decimal

from hypothesis import strategies as st

from deadringer.anatomy.schema import Field, Schema, Value

# Printable ASCII; COBOL data files in the corpses are ASCII text.
_ALNUM_ALPHABET = st.characters(min_codepoint=32, max_codepoint=126)


def field_strategy(f: Field) -> st.SearchStrategy[Value]:
    if f.kind == "alnum":
        return st.text(_ALNUM_ALPHABET, max_size=f.length).map(lambda s: s.ljust(f.length))
    hi = f.max_unscaled
    lo = -hi if f.signed else 0
    edges = sorted({v for v in (0, 1, -1, hi, hi - 1, lo, lo + 1) if lo <= v <= hi})
    unscaled = st.one_of(st.sampled_from(edges), st.integers(min_value=lo, max_value=hi))
    return unscaled.map(lambda n: Decimal(n).scaleb(-f.scale))


def record_strategy(
    schema: Schema, overrides: dict[str, st.SearchStrategy[Value]] | None = None
) -> st.SearchStrategy[dict[str, Value]]:
    """Strategy for one record (data fields only; FILLER is encoded as spaces)."""
    overrides = overrides or {}
    return st.fixed_dictionaries(
        {f.name: overrides.get(f.name, field_strategy(f)) for f in schema.data_fields}
    )
