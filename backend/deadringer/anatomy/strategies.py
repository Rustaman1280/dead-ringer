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
    # Ordered by magnitude: Hypothesis shrinks sampled_from toward the first element, so
    # counterexamples shrink toward small, readable numbers rather than PIC extremes.
    edges = sorted({v for v in (0, 1, -1, hi, hi - 1, lo, lo + 1) if lo <= v <= hi}, key=abs)

    # "Human" numbers with few significant digits (15.00, 0.1000, 250.50). Real data looks
    # like this, and these values land exactly on rounding ties far more often than uniform
    # random ones, which is where float/round() ports drift by a cent.
    def round_number(parts: tuple[int, int, bool]) -> int:
        mantissa, exponent, negative = parts
        n = min(mantissa * 10**exponent, hi)
        return -n if negative and f.signed else n

    round_numbers = st.tuples(
        st.integers(1, 999), st.integers(0, max(0, f.digits - 1)), st.booleans()
    ).map(round_number)

    # one_of picks branches uniformly, so listing round_numbers twice doubles its weight.
    unscaled = st.one_of(
        st.sampled_from(edges),
        round_numbers,
        round_numbers,
        st.integers(min_value=lo, max_value=hi),
    )
    return unscaled.map(lambda n: Decimal(n).scaleb(-f.scale))


def record_strategy(
    schema: Schema, overrides: dict[str, st.SearchStrategy[Value]] | None = None
) -> st.SearchStrategy[dict[str, Value]]:
    """Strategy for one record (data fields only; FILLER is encoded as spaces)."""
    overrides = overrides or {}
    return st.fixed_dictionaries(
        {f.name: overrides.get(f.name, field_strategy(f)) for f in schema.data_fields}
    )
