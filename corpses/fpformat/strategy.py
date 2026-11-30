"""Input generator for fpformat.

Calls mix the three ways old code passes numbers (strings, ints, floats) and aim at the
places a port breaks: values that end in 5 (decimal rounding vs binary floats), carries
through runs of 9s, leading zeros, exponents, negative digit counts, integers too big for 64
bits (Python 2 longs), inf/nan, and strings that are not numbers at all.
"""

from hypothesis import strategies as st

DIGITS = st.text("0123456789", max_size=12)


@st.composite
def _number_text(draw):
    sign = draw(st.sampled_from(["", "", "-", "+"]))
    whole = draw(st.one_of(DIGITS, st.sampled_from(["0", "00", "9", "99", "999", "1"])))
    frac = draw(
        st.one_of(
            st.just(""),
            DIGITS.map(lambda d: "." + d),
            st.sampled_from([".5", ".25", ".125", ".995", ".9999", ".0", "."]),
        )
    )
    expo = draw(
        st.one_of(
            st.just(""),
            st.builds(
                lambda e, n: e + n,
                st.sampled_from(["e", "E", "e+", "e-", "E-"]),
                st.integers(0, 40).map(str),
            ),
        )
    )
    return sign + whole + frac + expo


@st.composite
def _x(draw):
    kind = draw(st.sampled_from(["str", "str", "int", "float", "float"]))
    if kind == "str":
        text = draw(
            st.one_of(
                _number_text(),
                st.sampled_from(["", ".", "-", "+", "abc", "1.2.3", " 1", "1e", "0x10", "inf"]),
                st.text(st.characters(min_codepoint=32, max_codepoint=126), max_size=6),
            )
        )
        return kind, text
    if kind == "int":
        n = draw(
            st.one_of(
                st.integers(-10**6, 10**6),
                st.integers(-(2**70), 2**70),
                st.sampled_from([2**63 - 1, 2**63, -(2**63), -(2**63) - 1, 0]),
            )
        )
        return kind, str(n)
    f = draw(
        st.one_of(
            st.floats(allow_nan=True, allow_infinity=True),
            st.decimals(min_value=-10**6, max_value=10**6, places=3, allow_nan=False).map(float),
            st.sampled_from([2.675, 1.005, 0.125, 0.5, 1.5, 2.5, 1e16, 1e-7, 123456.0, -0.0]),
        )
    )
    # repr() is the shortest round-trip text; Python 2.7 and 3 agree on it.
    return kind, repr(f)


@st.composite
def _call(draw):
    x_type, x = draw(_x())
    return {
        "fn": draw(st.sampled_from(["fix", "sci"])),
        "x_type": x_type,
        "x": x,
        "digs": str(draw(st.integers(-6, 12))),
    }


def build(corpse):
    return st.fixed_dictionaries({"INPUT": st.lists(_call(), min_size=1, max_size=6)})
