"""Golden tests for the CardDemo corpse: the unchanged CBACT04C runs under GnuCOBOL."""

import os
from decimal import Decimal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from deadringer.corpse import load_corpse
from deadringer.witness.engine import _execute
from tests.conftest import REPO, requires_cobc

CARDDEMO = REPO / "corpses" / "carddemo"
SAMPLE = CARDDEMO / "sample"


def sample_files(corpse):
    return {d.name: (SAMPLE / f"{d.name}.dat").read_bytes() for d in corpse.inputs}


def test_original_source_is_unchanged():
    # ADAPTATION.md promises zero edits to the AWS source. Guard it (sha256 of upstream file).
    import hashlib

    digest = hashlib.sha256((CARDDEMO / "original/cbl/CBACT04C.cbl").read_bytes()).hexdigest()
    assert digest == (CARDDEMO / "original/CBACT04C.sha256").read_text().split()[0]


@requires_cobc
def test_sample_run_matches_golden_output():
    corpse = load_corpse(CARDDEMO)
    out = _execute(corpse.legacy_crypt(), corpse.contract(), sample_files(corpse))
    assert out.status == "ok", out.detail
    for name, data in out.raw.items():
        golden = (SAMPLE / "expected" / f"{name}.dat").read_bytes()
        assert data == golden, f"{name} differs from golden output"


@requires_cobc
def test_known_business_facts_of_the_sample():
    corpse = load_corpse(CARDDEMO)
    out = _execute(corpse.legacy_crypt(), corpse.contract(), sample_files(corpse))
    tx = out.outputs["TRANSACT"]
    # 1500.00 * 18.99 / 1200 = 23.7375 -> truncated (no ROUNDED) to 23.73
    assert tx[0]["TRAN-AMT"] == Decimal("23.73")
    assert tx[0]["TRAN-ID"] == "2026-10-31000001"
    # SILVER has no rate for 01/0001, so the DEFAULT group rate (15.00) is used
    assert tx[2]["TRAN-AMT"] == Decimal("12.50")
    accounts = {int(a["ACCT-ID"]): a for a in out.outputs["ACCTFILE"]}
    assert accounts[1]["ACCT-CURR-BAL"] == Decimal("1968.95")
    assert accounts[1]["ACCT-CURR-CYC-CREDIT"] == 0
    # Legacy quirk: the LAST account processed is never rewritten (its cycle totals remain).
    assert accounts[3]["ACCT-CURR-CYC-CREDIT"] == Decimal("120.00")


@requires_cobc
@settings(max_examples=25, deadline=None, database=None)
@given(st.data())
def test_generated_banks_mostly_run_to_completion(data):
    corpse = _CORPSE
    case = data.draw(corpse.contract().strategy())
    out = _execute(corpse.legacy_crypt(), corpse.contract(), corpse.contract().encode(case))
    assert out.status in ("ok", "abend")
    if out.status == "ok":
        assert out.decode_error is None


_CORPSE = load_corpse(CARDDEMO)


@pytest.mark.skipif(os.environ.get("RINGER_SLOW") != "1", reason="set RINGER_SLOW=1")
@requires_cobc
def test_generated_banks_are_mostly_valid_not_abends():
    contract = _CORPSE.contract()
    statuses = []

    @settings(max_examples=60, deadline=None, database=None)
    @given(contract.strategy())
    def run(case):
        statuses.append(_execute(_CORPSE.legacy_crypt(), contract, contract.encode(case)).status)

    run()
    assert statuses.count("ok") / len(statuses) > 0.7


@requires_cobc
def test_reference_port_is_a_dead_ringer():
    from deadringer.witness import verify

    v = verify(_CORPSE.legacy_crypt(), _CORPSE.port_crypt(), _CORPSE.contract(), cases=40, seed=3)
    assert v.equivalent, v.counterexample
    assert v.fields["TRANSACT.TRAN-AMT"].compared > 0


@requires_cobc
def test_naive_port_is_rejected_with_a_readable_counterexample():
    from deadringer.witness import verify

    naive = _CORPSE.port_crypt(CARDDEMO / "port" / "naive.py")
    v = verify(_CORPSE.legacy_crypt(), naive, _CORPSE.contract(), cases=100, seed=0)
    assert not v.equivalent
    assert sum(len(r) for r in v.counterexample.inputs.values()) <= 4
