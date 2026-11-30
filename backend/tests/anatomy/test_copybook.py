from pathlib import Path

import pytest

from deadringer.anatomy import AnatomyError, parse_copybook

CPY = Path(__file__).resolve().parents[3] / "corpses" / "carddemo" / "original" / "cpy"


def cb(*lines: str) -> str:
    """Build fixed-format source: 7 leading columns, code from column 8."""
    return "\n".join("       " + line for line in lines)


def test_carddemo_account_record_layout():
    s = parse_copybook((CPY / "CVACT01Y.cpy").read_text())
    assert s.name == "ACCOUNT-RECORD"
    assert s.length == 300  # matches FD-ACCTFILE-REC: 11 + 289
    bal = s.field("ACCT-CURR-BAL")
    assert (bal.kind, bal.digits, bal.scale, bal.signed) == ("display", 12, 2, True)
    assert bal.offset == 12 and bal.length == 12
    assert s.fields[-1].filler and s.fields[-1].length == 178


@pytest.mark.parametrize(
    ("cpy", "length"),
    [("CVACT03Y", 50), ("CVTRA01Y", 50), ("CVTRA02Y", 50), ("CVTRA05Y", 350)],
)
def test_carddemo_record_lengths_match_the_fds(cpy, length):
    assert parse_copybook((CPY / f"{cpy}.cpy").read_text()).length == length


def test_group_items_are_recorded():
    s = parse_copybook((CPY / "CVTRA01Y.cpy").read_text())
    assert s.groups["TRAN-CAT-KEY"] == (0, 17)
    assert s.field("TRANCAT-CD").path == ("TRAN-CAT-BAL-RECORD", "TRAN-CAT-KEY")


def test_comp3_lengths_and_occurs_expansion():
    s = parse_copybook(
        cb(
            "01  R.",
            "    05  AMT      PIC S9(7)V99 COMP-3.",
            "    05  QTY      PIC 9(4) USAGE IS PACKED-DECIMAL.",
            "    05  ITEM OCCURS 3 TIMES.",
            "        10  CODE PIC X(2).",
            "        10  N    PIC 9.",
            "    05  FLAG     PIC X VALUE 'Y'.",
            "        88  IS-ON VALUE 'Y'.",
        )
    )
    assert s.field("AMT").length == 5
    assert s.field("QTY").length == 3
    assert [f.name for f in s.fields][2:8] == [
        "CODE(1)",
        "N(1)",
        "CODE(2)",
        "N(2)",
        "CODE(3)",
        "N(3)",
    ]
    assert s.length == 5 + 3 + 9 + 1


def test_comment_lines_and_sequence_area_are_ignored():
    text = "\n".join(
        [
            "000100 01  R.",
            "000200*    05  GONE PIC X(99).",
            "000300     05  A PIC X(3).".ljust(72) + "SEQ00001",  # columns 73-80 are ignored
        ]
    )
    s = parse_copybook(text)
    assert [f.name for f in s.fields] == ["A"]


def test_value_literal_with_period_does_not_split_entries():
    s = parse_copybook(cb("01  R.", "    05  T PIC X(8) VALUE 'A. B. C.'.", "    05  U PIC 9."))
    assert [f.name for f in s.fields] == ["T", "U"]


@pytest.mark.parametrize(
    ("clause", "message"),
    [
        ("05  A PIC 9(4) COMP.", "A: COMP/BINARY"),
        ("05  A PIC ZZ9.99.", "A: unsupported PIC"),
        ("05  A REDEFINES B PIC X.", "A: REDEFINES"),
        ("05  A PIC X OCCURS 1 TO 5 DEPENDING ON N.", "A: OCCURS"),
        ("05  A PIC S9(3) SIGN LEADING SEPARATE.", "A: SIGN"),
    ],
)
def test_unsupported_clauses_name_field_and_clause(clause, message):
    with pytest.raises(AnatomyError, match=message.split(": ")[1].split()[0]) as err:
        parse_copybook(cb("01  R.", "    05  B PIC X.", "    " + clause))
    assert str(err.value).startswith("A:")


def test_select_record_by_name():
    text = cb("01  FIRST.", "    05 A PIC X.", "01  SECOND.", "    05 B PIC 99.")
    assert parse_copybook(text, record="second").length == 2
    with pytest.raises(AnatomyError, match="not found"):
        parse_copybook(text, record="third")
