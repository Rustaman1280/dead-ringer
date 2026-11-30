from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from deadringer.anatomy import (
    AnatomyError,
    DecodeError,
    Field,
    decode_field,
    decode_file,
    decode_record,
    encode_field,
    encode_file,
    encode_record,
    parse_copybook,
)
from deadringer.anatomy.strategies import field_strategy, record_strategy
from deadringer.crypt import CobolCrypt
from tests.conftest import requires_cobc


def num(digits, scale=0, signed=False, kind="display"):
    length = digits // 2 + 1 if kind == "packed" else digits
    return Field("N", kind, 0, length, digits=digits, scale=scale, signed=signed)


# Byte layouts observed from GnuCOBOL 3.2 (see test_matches_bytes_written_by_gnucobol).
@pytest.mark.parametrize(
    ("field", "value", "raw"),
    [
        (num(5, 2, True), Decimal("-12.34"), b"0123t"),
        (num(5, 2, True), Decimal("12.34"), b"01234"),
        (num(3), Decimal(7), b"007"),
        (num(5, 2, True, "packed"), Decimal("-12.34"), bytes.fromhex("01234d")),
        (num(5, 2, True, "packed"), Decimal("12.34"), bytes.fromhex("01234c")),
        (num(4, 0, False, "packed"), Decimal(1234), bytes.fromhex("01234f")),
        (Field("T", "alnum", 0, 5), "ab   ", b"ab   "),
    ],
)
def test_known_encodings(field, value, raw):
    assert encode_field(field, value) == raw
    assert decode_field(field, raw) == value


def test_ebcdic_style_overpunch_is_accepted_on_decode():
    f = num(3, 0, True)
    assert decode_field(f, b"12}") == Decimal(-120)
    assert decode_field(f, b"12A") == Decimal(121)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        (num(3), Decimal(1000)),  # overflow
        (num(3), Decimal(-1)),  # sign in unsigned field
        (num(3, 1), Decimal("1.25")),  # too many decimals
        (Field("T", "alnum", 0, 2), "abc"),
    ],
)
def test_values_that_do_not_fit_are_rejected(field, value):
    with pytest.raises(AnatomyError):
        encode_field(field, value)


def test_garbage_is_a_decode_error_naming_the_field():
    with pytest.raises(DecodeError, match="N:"):
        decode_field(num(3), b"1x3")
    with pytest.raises(DecodeError, match="sign"):
        decode_field(num(3, 0, False, "packed"), bytes.fromhex("0123"))


# --- properties ---------------------------------------------------------------------------

FIELDS = st.one_of(
    st.builds(
        lambda d, s, sg, k: Field(
            "N", k, 0, d // 2 + 1 if k == "packed" else d, digits=d, scale=min(s, d), signed=sg
        ),
        st.integers(1, 18),
        st.integers(0, 6),
        st.booleans(),
        st.sampled_from(["display", "packed"]),
    ),
    st.integers(1, 40).map(lambda n: Field("T", "alnum", 0, n)),
)


@given(FIELDS.flatmap(lambda f: st.tuples(st.just(f), field_strategy(f))))
def test_field_roundtrip(pair):
    f, value = pair
    raw = encode_field(f, value)
    assert len(raw) == f.length
    assert decode_field(f, raw) == value


ACCOUNT = parse_copybook(
    "\n".join(
        "       " + line
        for line in [
            "01  ACCT.",
            "    05  ID     PIC 9(11).",
            "    05  NAME   PIC X(20).",
            "    05  BAL    PIC S9(10)V99.",
            "    05  RATE   PIC S9(4)V99 COMP-3.",
            "    05  FILLER PIC X(5).",
        ]
    )
)


@given(st.lists(record_strategy(ACCOUNT), max_size=20))
def test_file_roundtrip_fixed(records):
    data = encode_file(ACCOUNT, records, framing="fixed")
    assert decode_file(ACCOUNT, data, framing="fixed") == records


def test_line_framing_restores_trailing_spaces_stripped_by_cobol():
    display_only = parse_copybook(
        "       01  R.\n       05  ID PIC 9(3).\n       05  NAME PIC X(10)."
    )
    data = b"001BOB\n"  # what GnuCOBOL writes for "001BOB       "
    assert decode_file(display_only, data) == [{"ID": Decimal(1), "NAME": "BOB".ljust(10)}]


def test_line_framing_refuses_packed_bytes_that_look_like_newlines():
    # -0.10 in S9(4)V99 COMP-3 packs to 00 00 01 0D, and 0x0D is a carriage return.
    rec = {"ID": Decimal(1), "NAME": " " * 20, "BAL": Decimal(0), "RATE": Decimal("-0.10")}
    with pytest.raises(AnatomyError, match="binary"):
        encode_file(ACCOUNT, [rec], framing="line")


def test_encode_record_requires_data_fields():
    with pytest.raises(AnatomyError, match="NAME: missing"):
        encode_record(ACCOUNT, {"ID": Decimal(1)})


# --- cross-check against the real compiler ---------------------------------------------------

_WRITER = """\
       IDENTIFICATION DIVISION.
       PROGRAM-ID. WRITER.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT O ASSIGN TO "OUTFILE" ORGANIZATION IS SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  O.
       01  R.
           05 A   PIC S9(3)V99.
           05 B   PIC S9(5)V99 COMP-3.
           05 C   PIC 9(4) COMP-3.
           05 D   PIC X(4).
           05 E   PIC S9(2).
       PROCEDURE DIVISION.
           OPEN OUTPUT O
           MOVE -12.34 TO A
           MOVE 98765.43 TO B
           MOVE 42 TO C
           MOVE "AB" TO D
           MOVE -5 TO E
           WRITE R
           MOVE 999.99 TO A
           MOVE -0.01 TO B
           MOVE 9999 TO C
           MOVE "WXYZ" TO D
           MOVE 0 TO E
           WRITE R
           CLOSE O
           STOP RUN.
"""


@requires_cobc
def test_matches_bytes_written_by_gnucobol(tmp_path):
    src = tmp_path / "writer.cbl"
    src.write_text(_WRITER)
    out = CobolCrypt(src, inputs=()).run({}).output
    schema = parse_copybook(
        "\n".join(line for line in _WRITER.splitlines() if " 05 " in line or " 01  R" in line)
    )
    expected = [
        {
            "A": Decimal("-12.34"),
            "B": Decimal("98765.43"),
            "C": Decimal(42),
            "D": "AB  ",
            "E": Decimal(-5),
        },
        {
            "A": Decimal("999.99"),
            "B": Decimal("-0.01"),
            "C": Decimal(9999),
            "D": "WXYZ",
            "E": Decimal(0),
        },
    ]
    assert decode_file(schema, out, framing="fixed") == expected
    assert encode_file(schema, expected, framing="fixed") == out
    assert decode_record(schema, out[: schema.length])["A"] == Decimal("-12.34")
