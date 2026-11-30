import json

import pytest

from deadringer.agents import archaeologist, exorcist
from deadringer.agents.archaeologist import SpecError, cobol_paragraphs, extract_json
from deadringer.corpse import load_corpse
from deadringer.llm import CachedProvider, FakeProvider, LLMError
from deadringer.resurrection import resurrect
from tests.conftest import FIXTURES, REPO, requires_cobc

INTEREST = FIXTURES / "corpses" / "interest"

SPEC = {
    "program": "INTEREST",
    "summary": "Computes monthly interest for each account record.",
    "files": [
        {"name": "INFILE", "role": "input", "description": "accounts"},
        {"name": "OUTFILE", "role": "output", "description": "interest per account"},
    ],
    "paragraphs": [
        {"name": "MAIN-PARA", "purpose": "loop over records"},
        {"name": "CALC-PARA", "purpose": "compute interest"},
    ],
    "rules": [
        {
            "id": "R1",
            "title": "Monthly interest",
            "when": "a record is read",
            "shall": "write balance * rate / 12 ROUNDED to 2 decimals",
            "source": ["CALC-PARA"],
            "edge_cases": ["exact half cents round away from zero"],
        }
    ],
    "quirks": [],
}


def fenced(code: str) -> str:
    return f"Here is the port:\n```python\n{code}```\nDone."


def test_paragraphs_of_carddemo():
    src = (REPO / "corpses/carddemo/original/cbl/CBACT04C.cbl").read_text()
    paragraphs = cobol_paragraphs(src)
    assert paragraphs[0] == "0000-TCATBALF-OPEN"
    assert "1300-COMPUTE-INTEREST" in paragraphs
    assert "9999-ABEND-PROGRAM" in paragraphs


def test_extract_json_tolerates_fences_and_prose():
    assert extract_json('Sure!\n```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('prefix {"a": {"b": 2}} suffix') == {"a": {"b": 2}}
    with pytest.raises(SpecError):
        extract_json("no json here")


def test_spec_rules_must_cite_real_paragraphs():
    bad = json.loads(json.dumps(SPEC))
    bad["rules"][0]["source"] = ["NOWHERE-PARA"]
    with pytest.raises(SpecError, match="unknown paragraph"):
        archaeologist.validate_spec(bad, ["MAIN-PARA", "CALC-PARA"])


def test_excavate_retries_once_with_the_validation_error():
    corpse = load_corpse(INTEREST)
    llm = FakeProvider(["not json at all", json.dumps(SPEC)])
    spec = archaeologist.excavate(corpse, llm)
    assert spec.program == "INTEREST"
    assert "rejected" in llm.calls[1][1]


def test_excavate_gives_up_after_two_bad_answers():
    corpse = load_corpse(INTEREST)
    with pytest.raises(LLMError):
        archaeologist.excavate(corpse, FakeProvider(["nope", "still nope"]))


def test_prompts_contain_source_layout_and_steering():
    corpse = load_corpse(INTEREST)
    system, task = archaeologist.build_prompt(corpse)
    assert "CALC-PARA" in task and "IN-REC" in task
    assert '"rules"' in system  # JSON braces survived templating
    spec = archaeologist.validate_spec(json.loads(json.dumps(SPEC)), ["CALC-PARA", "MAIN-PARA"])
    system, task = exorcist.build_prompt(corpse, spec)
    assert "ROUNDED" in system  # cobol-semantics steering is injected
    assert "| 4 | 9 | 9(7)V9(2) | IN-BALANCE |" in task


def test_requirements_render_as_ears():
    spec = archaeologist.validate_spec(json.loads(json.dumps(SPEC)), ["CALC-PARA", "MAIN-PARA"])
    md = archaeologist.render_requirements(spec)
    assert "WHEN a record is read THEN the program SHALL write balance" in md
    assert "Source: `CALC-PARA`" in md


def test_cache_replays_without_a_model(tmp_path):
    recording = CachedProvider(tmp_path, FakeProvider(["answer"]))
    assert recording.complete("sys", "prompt") == "answer"
    replay = CachedProvider(tmp_path, None)
    assert replay.complete("sys", "prompt") == "answer"
    with pytest.raises(LLMError, match="replay"):
        replay.complete("sys", "other prompt")


@requires_cobc
def test_loop_repairs_a_wrong_port_and_rises_in_round_two(tmp_path):
    corpse = load_corpse(INTEREST)
    wrong = (INTEREST / "port" / "float_round.py").read_text()
    right = (INTEREST / "port" / "good.py").read_text()
    llm = FakeProvider([json.dumps(SPEC), fenced(wrong), fenced(right)])
    events = []
    result = resurrect(corpse, llm, workdir=tmp_path, cases=300, seed=1, on_event=events.append)
    assert result.state == "risen", result.error
    assert [r.verdict.equivalent for r in result.rounds] == [False, True]
    # The repair prompt carried the Witness counterexample.
    assert "Differences:" in llm.calls[2][1] and "OUT-INTEREST" in llm.calls[2][1]
    states = [e["state"] for e in events if e["type"] == "state"]
    assert states == [
        "excavating",
        "transcribing",
        "exorcising",
        "witnessing",
        "exorcising",
        "witnessing",
        "risen",
    ]
    assert (tmp_path / "port.py").read_text() == right
    assert (tmp_path / "requirements.md").exists()


@requires_cobc
def test_loop_stops_restless_after_max_rounds(tmp_path):
    corpse = load_corpse(INTEREST)
    wrong = fenced((INTEREST / "port" / "float_round.py").read_text())
    llm = FakeProvider([json.dumps(SPEC), wrong, wrong])
    result = resurrect(corpse, llm, workdir=tmp_path, max_rounds=2, cases=300, seed=1)
    assert result.state == "restless"
    assert len(result.rounds) == 2
    assert result.final_verdict.counterexample is not None


def test_model_failure_ends_restless_with_error(tmp_path):
    corpse = load_corpse(INTEREST)
    result = resurrect(corpse, FakeProvider([]), workdir=tmp_path)
    assert result.state == "restless"
    assert "LLMError" in result.error
