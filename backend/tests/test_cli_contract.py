"""The Kiro Crew agents parse `ringer ... --json`. These tests pin that contract."""

import json

from typer.testing import CliRunner

from deadringer.cli import app
from tests.agents.test_agents import SPEC
from tests.conftest import FIXTURES, REPO, requires_cobc

runner = CliRunner()
INTEREST = FIXTURES / "corpses" / "interest"


def run_json(*args: str) -> tuple[int, dict]:
    result = runner.invoke(app, [*args, "--json"])
    return result.exit_code, json.loads(result.stdout.strip().splitlines()[-1])


def test_anatomy_json_contract():
    code, out = run_json("anatomy", str(REPO / "corpses/carddemo/original/cpy/CVTRA01Y.cpy"))
    assert code == 0 and out["ok"] is True
    schema = out["schema"]
    assert set(schema) == {"name", "length", "fields"}
    assert set(schema["fields"][0]) >= {"name", "pic", "offset", "length", "filler"}


def test_prompt_json_contract():
    code, out = run_json("prompt", "archaeologist", str(INTEREST))
    assert code == 0
    assert set(out) == {"ok", "role", "system", "task"}
    assert "CALC-PARA" in out["task"]


def test_spec_check_accepts_valid_and_rejects_invalid(tmp_path):
    good = tmp_path / "spec.json"
    good.write_text(json.dumps(SPEC))
    code, out = run_json("spec-check", str(INTEREST), str(good), "--out", str(tmp_path))
    assert (code, out) == (0, {"ok": True, "program": "INTEREST", "rules": 1})
    assert (tmp_path / "requirements.md").exists()

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({**SPEC, "rules": [{**SPEC["rules"][0], "source": ["NOPE"]}]}))
    code, out = run_json("spec-check", str(INTEREST), str(bad))
    assert code == 1 and out["ok"] is False and "NOPE" in out["message"]


@requires_cobc
def test_verify_json_contract_and_repair_prompt(tmp_path):
    port = INTEREST / "port" / "float_round.py"
    code, out = run_json("verify", str(INTEREST), "--port", str(port), "--seed", "1")
    assert code == 1  # exit status tells the agent restless without parsing
    v = out["verdict"]
    assert set(v) >= {"equivalent", "cases_run", "seed", "fields", "counterexample", "error"}
    assert v["equivalent"] is False

    verdict = tmp_path / "verdict.json"
    verdict.write_text(json.dumps(out))
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC))
    code, prompt = run_json(
        "prompt",
        "repair",
        str(INTEREST),
        "--spec",
        str(spec),
        "--port",
        str(port),
        "--verdict",
        str(verdict),
    )
    assert code == 0
    assert "OUT-INTEREST" in prompt["task"] and "Previous port" in prompt["task"]
