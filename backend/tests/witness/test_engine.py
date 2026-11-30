import sys
from decimal import Decimal

from deadringer.corpse import load_corpse
from deadringer.crypt import CommandCrypt
from deadringer.witness import verify
from tests.conftest import FIXTURES, requires_cobc

CORPSE = FIXTURES / "corpses" / "interest"
PORTS = CORPSE / "port"


@requires_cobc
def test_correct_port_is_equivalent():
    corpse = load_corpse(CORPSE)
    v = verify(corpse.legacy_crypt(), corpse.port_crypt(), corpse.contract(), cases=60, seed=7)
    assert v.equivalent, v.counterexample
    assert v.cases_run == 60
    assert v.records_compared > 0
    assert v.fields["OUTFILE.OUT-INTEREST"].compared == v.records_compared
    assert v.fields["OUTFILE.OUT-INTEREST"].mismatched == 0


@requires_cobc
def test_one_cent_float_bug_is_caught_and_shrunk():
    corpse = load_corpse(CORPSE)
    port = corpse.port_crypt(PORTS / "float_round.py")
    v = verify(corpse.legacy_crypt(), port, corpse.contract(), cases=300, seed=1)
    assert not v.equivalent
    cx = v.counterexample
    assert cx is not None
    # Shrunk to a single record showing a one-cent difference.
    assert len(cx.inputs["INFILE"]) == 1
    [m] = [m for m in cx.mismatches if m.kind == "value"]
    assert m.field == "OUT-INTEREST"
    assert abs(Decimal(m.old) - Decimal(m.new)) == Decimal("0.01")


@requires_cobc
def test_same_seed_same_verdict():
    corpse = load_corpse(CORPSE)
    port = corpse.port_crypt(PORTS / "float_round.py")
    a = verify(corpse.legacy_crypt(), port, corpse.contract(), cases=300, seed=1)
    b = verify(corpse.legacy_crypt(), port, corpse.contract(), cases=300, seed=1)
    assert a.counterexample == b.counterexample
    assert a.cases_run == b.cases_run


@requires_cobc
def test_crashing_port_is_reported_as_abend():
    corpse = load_corpse(CORPSE)
    crash = CommandCrypt("crash", [sys.executable, "-c", "raise SystemExit(9)"])
    v = verify(corpse.legacy_crypt(), crash, corpse.contract(), cases=20, seed=0)
    assert not v.equivalent
    assert v.counterexample.mismatches[0].kind == "abend"
    assert "code 9" in v.counterexample.new


@requires_cobc
def test_garbage_output_is_a_decode_mismatch():
    corpse = load_corpse(CORPSE)
    junk = CommandCrypt(
        "junk", [sys.executable, "-c", "open('OUTFILE','w').write('A001XXXXXXXXX\\n')"]
    )
    v = verify(corpse.legacy_crypt(), junk, corpse.contract(), cases=20, seed=0)
    assert not v.equivalent
    assert v.counterexample.mismatches[0].kind in {"decode", "count"}


@requires_cobc
def test_progress_is_reported():
    corpse = load_corpse(CORPSE)
    events = []
    verify(
        corpse.legacy_crypt(),
        corpse.port_crypt(),
        corpse.contract(),
        cases=10,
        seed=0,
        on_progress=events.append,
    )
    assert events[-1]["cases_run"] == 10
    assert all(e["phase"] == "witnessing" for e in events)
