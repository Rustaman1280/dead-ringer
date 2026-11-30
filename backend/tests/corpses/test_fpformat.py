"""The fpformat corpse: unchanged Python 2.7 stdlib module, run under a real Python 2.7."""

import hashlib
import json

import pytest

from deadringer.agents import archaeologist, exorcist
from deadringer.corpse import load_corpse
from deadringer.crypt.python2 import find_python2
from deadringer.witness import verify
from deadringer.witness.engine import _execute
from tests.conftest import REPO

FPFORMAT = REPO / "corpses" / "fpformat"
requires_py2 = pytest.mark.skipif(find_python2() is None, reason="Python 2.7 not available")


def call(fn, x_type, x, digs):
    return {"fn": fn, "x_type": x_type, "x": x, "digs": str(digs)}


def test_original_is_the_unchanged_stdlib_file():
    digest = hashlib.sha256((FPFORMAT / "original/fpformat.py").read_bytes()).hexdigest()
    assert digest == (FPFORMAT / "original/fpformat.sha256").read_text().split()[0]


def test_units_and_prompts_are_python_flavoured():
    corpse = load_corpse(FPFORMAT)
    assert archaeologist.program_units(corpse) == [
        "NotANumber",
        "extract",
        "unexpo",
        "roundfrac",
        "fix",
        "sci",
        "test",
    ]
    system, task = archaeologist.build_prompt(corpse)
    assert "Python 2 module" in system and "```python" in task
    spec = archaeologist.validate_spec(
        {
            "program": "fpformat",
            "summary": "s",
            "files": [],
            "rules": [{"id": "R1", "title": "t", "when": "w", "shall": "s", "source": ["fix"]}],
        },
        archaeologist.program_units(corpse),
    )
    system, task = exorcist.build_prompt(corpse, spec)
    assert "round()" in system  # python2-semantics steering is injected, not COBOL's
    assert "ROUNDED" not in system
    assert '"fn", "x_type", "x", "digs"' in task


@requires_py2
def test_python2_behaviour_that_ports_get_wrong():
    corpse = load_corpse(FPFORMAT)
    calls = [
        call("fix", "float", "2.675", 2),  # decimal text rounding: 2.68 (Python 3 gives 2.67)
        call("fix", "int", str(2**64), 2),  # long repr ends in L: returned unchanged
        call("fix", "str", "abc", 2),  # not a number: returned unchanged
        call("sci", "str", "abc", 2),  # ... but sci raises
        call("fix", "str", "", 0),  # empty string is a number (zero)
        call("sci", "float", "123456.0", 3),
    ]
    out = _execute(
        corpse.legacy_crypt(), corpse.contract(), corpse.contract().encode({"INPUT": calls})
    )
    assert out.status == "ok", out.detail
    assert out.outputs["OUTPUT"] == [
        {"result": "2.68", "error": ""},
        {"result": "18446744073709551616L", "error": ""},
        {"result": "abc", "error": ""},
        {"result": "", "error": "NotANumber"},
        {"result": "0", "error": ""},
        {"result": "1.235e+005", "error": ""},
    ]


@requires_py2
def test_reference_port_is_a_dead_ringer():
    corpse = load_corpse(FPFORMAT)
    v = verify(corpse.legacy_crypt(), corpse.port_crypt(), corpse.contract(), cases=80, seed=4)
    assert v.equivalent, v.counterexample


@requires_py2
def test_naive_port_is_rejected():
    corpse = load_corpse(FPFORMAT)
    naive = corpse.port_crypt(FPFORMAT / "port" / "naive.py")
    v = verify(corpse.legacy_crypt(), naive, corpse.contract(), cases=80, seed=0)
    assert not v.equivalent


@requires_py2
def test_forgetting_the_long_suffix_is_caught(tmp_path):
    """Mutation test: the generator must reach integers beyond 64 bits."""
    corpse = load_corpse(FPFORMAT)
    src = (FPFORMAT / "port" / "reference.py").read_text()
    mutant = tmp_path / "mutant.py"
    mutant.write_text(src.replace('return repr(x) + "L"', "return repr(x)"))
    v = verify(
        corpse.legacy_crypt(), corpse.port_crypt(mutant), corpse.contract(), cases=300, seed=0
    )
    assert not v.equivalent
    shown = json.dumps(v.counterexample.inputs)
    assert '"x_type": "int"' in shown
