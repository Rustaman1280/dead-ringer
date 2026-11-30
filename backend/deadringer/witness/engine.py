"""The Witness: differential property-based testing of a legacy program against its port.

Both implementations receive the same generated input files. Outputs are decoded with the
output schemas and compared field by field. On the first divergence Hypothesis shrinks the
input to a minimal counterexample, which is what the Exorcist receives and the UI shows.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from typing import Any, Literal

from hypothesis import HealthCheck, Phase, given, settings
from hypothesis import seed as hypothesis_seed
from hypothesis.errors import Flaky

from deadringer.anatomy import AnatomyError
from deadringer.crypt import Crypt, RunFailed, RunTimedOut
from deadringer.witness.contract import Case, Contract, Records

MAX_REPORTED_MISMATCHES = 20

MismatchKind = Literal["value", "count", "abend", "decode", "stdout"]


@dataclass(frozen=True)
class Outcome:
    """What one implementation did with one input."""

    status: Literal["ok", "abend", "timeout"]
    outputs: dict[str, Records] = field(default_factory=dict)
    raw: dict[str, bytes] = field(default_factory=dict)
    stdout: str = ""
    returncode: int | None = None
    detail: str = ""
    decode_error: str | None = None
    isolation: str = "none"

    def summary(self) -> str:
        if self.status == "ok":
            return (
                "completed" if not self.decode_error else f"unreadable output: {self.decode_error}"
            )
        if self.status == "abend":
            return f"abended with code {self.returncode}"
        return "timed out"


@dataclass(frozen=True)
class Mismatch:
    kind: MismatchKind
    file: str | None = None
    record: int | None = None
    field: str | None = None
    old: str | None = None
    new: str | None = None


@dataclass
class FieldStat:
    compared: int = 0
    mismatched: int = 0


@dataclass
class Counterexample:
    inputs: dict[str, list[dict[str, str]]]
    mismatches: list[Mismatch]
    old: str
    new: str


@dataclass
class Verdict:
    contract: str
    old: str
    new: str
    seed: int
    equivalent: bool
    cases_run: int = 0
    records_compared: int = 0
    executions: int = 0
    duration_s: float = 0.0
    isolation: str = "none"
    fields: dict[str, FieldStat] = field(default_factory=dict)
    counterexample: Counterexample | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ContractError(Exception):
    """The legacy side produced output that its own contract cannot decode."""


class _Diverged(Exception):
    def __init__(self, mismatches: list[Mismatch]):
        super().__init__(f"{len(mismatches)} mismatches")
        self.mismatches = mismatches


def _show(value: Any) -> str:
    return str(value) if isinstance(value, Decimal) else str(value)


def _execute(crypt: Crypt, contract: Contract, files: dict[str, bytes]) -> Outcome:
    try:
        res = crypt.run(files)
    except RunFailed as exc:
        return Outcome(
            "abend", returncode=exc.returncode, detail=exc.stderr[-2000:], stdout=exc.stdout
        )
    except RunTimedOut as exc:
        return Outcome("timeout", detail=str(exc))
    decoded: dict[str, Records] = {}
    error = None
    for spec in contract.outputs:
        try:
            recs = spec.decode(res.outputs.get(spec.name, b""))
        except AnatomyError as exc:
            error = f"{spec.name}: {exc}"
            break
        decoded[spec.name] = contract.normalise(spec.name, recs) if contract.normalise else recs
    return Outcome(
        "ok",
        outputs=decoded,
        raw=dict(res.outputs),
        stdout=res.stdout,
        decode_error=error,
        isolation=res.isolation,
    )


def compare(
    contract: Contract, old: Outcome, new: Outcome, stats: dict[str, FieldStat] | None
) -> list[Mismatch]:
    """Field-by-field comparison. `stats` is updated when given."""
    if old.status != "ok" or new.status != "ok":
        same_code = old.returncode == new.returncode or not contract.strict_abend_codes
        if old.status == new.status and same_code:
            return []  # both abended (or both hung): same observable behaviour
        return [Mismatch("abend", old=old.summary(), new=new.summary())]
    if old.decode_error:
        raise ContractError(f"legacy output does not match its layout: {old.decode_error}")
    if new.decode_error:
        return [Mismatch("decode", new=new.decode_error)]

    mismatches: list[Mismatch] = []
    for spec in contract.outputs:
        a, b = old.outputs[spec.name], new.outputs[spec.name]
        if len(a) != len(b):
            mismatches.append(Mismatch("count", file=spec.name, old=str(len(a)), new=str(len(b))))
        for i, (ra, rb) in enumerate(zip(a, b, strict=False)):
            for f in spec.schema.data_fields:
                key = f"{spec.name}.{f.name}"
                differs = ra[f.name] != rb[f.name]
                if stats is not None:
                    st = stats.setdefault(key, FieldStat())
                    st.compared += 1
                    st.mismatched += differs
                if differs:
                    mismatches.append(
                        Mismatch(
                            "value", spec.name, i, f.name, _show(ra[f.name]), _show(rb[f.name])
                        )
                    )
    if contract.compare_stdout and old.stdout != new.stdout:
        mismatches.append(Mismatch("stdout", old=old.stdout[-500:], new=new.stdout[-500:]))
    return mismatches


def _records_in(outcome: Outcome) -> int:
    return sum(len(r) for r in outcome.outputs.values())


def _plain(case: Case) -> dict[str, list[dict[str, str]]]:
    return {
        name: [{k: _show(v) for k, v in r.items()} for r in recs] for name, recs in case.items()
    }


ProgressFn = Callable[[dict[str, Any]], None]


def verify(
    old: Crypt,
    new: Crypt,
    contract: Contract,
    *,
    cases: int = 200,
    seed: int = 0,
    on_progress: ProgressFn | None = None,
    max_shrinks: int = 80,
    shrink_seconds: float = 20.0,
) -> Verdict:
    """Run the differential test and return a Verdict. Same seed, same result."""
    verdict = Verdict(
        contract=contract.name, old=old.name, new=new.name, seed=seed, equivalent=True
    )
    state: dict[str, Any] = {"failed": False, "last": None, "shrinks": 0, "failed_at": 0.0}
    started = time.monotonic()

    # Fields with zero comparisons still appear in the report.
    for spec in contract.outputs:
        for f in spec.schema.data_fields:
            verdict.fields[f"{spec.name}.{f.name}"] = FieldStat()

    @settings(
        max_examples=cases,
        database=None,
        deadline=None,
        derandomize=False,
        report_multiple_bugs=False,
        suppress_health_check=list(HealthCheck),
        phases=[Phase.explicit, Phase.generate, Phase.shrink],
        print_blob=False,
    )
    @hypothesis_seed(seed)
    @given(contract.strategy())
    def prop(case: Case) -> None:
        if state["failed"]:
            # Shrink budget: past it, stop running programs. Hypothesis then finishes with
            # the smallest failure found so far (it replays that one, so keep failing it).
            over_budget = (
                state["shrinks"] >= max_shrinks
                or time.monotonic() - state["failed_at"] > shrink_seconds
            )
            if over_budget:
                if case == state["last"][0]:
                    raise _Diverged(state["last"][1])
                return
            state["shrinks"] += 1
        files = contract.encode(case)
        a = _execute(old, contract, files)
        b = _execute(new, contract, files)
        verdict.executions += 1
        counting = not state["failed"]
        mismatches = compare(contract, a, b, verdict.fields if counting else None)
        if counting:
            verdict.cases_run += 1
            verdict.records_compared += _records_in(a)
            verdict.isolation = a.isolation
        if on_progress and (counting or verdict.executions % 10 == 0):
            on_progress(
                {
                    "phase": "shrinking" if state["failed"] else "witnessing",
                    "cases_run": verdict.cases_run,
                    "executions": verdict.executions,
                    "records_compared": verdict.records_compared,
                }
            )
        if mismatches:
            if not state["failed"]:
                state["failed_at"] = time.monotonic()
            state["failed"] = True
            # Hypothesis replays the minimal example last, so this ends up minimal.
            state["last"] = (case, mismatches, a, b)
            raise _Diverged(mismatches)

    def diverges(case: Case):
        files = contract.encode(case)
        a = _execute(old, contract, files)
        b = _execute(new, contract, files)
        verdict.executions += 1
        mismatches = compare(contract, a, b, None)
        return (case, mismatches, a, b) if mismatches else None

    try:
        prop()
    except _Diverged:
        # Hypothesis shrinks values well but sometimes leaves irrelevant records behind.
        # Finish with record-level delta debugging: drop any record the failure survives.
        best = state["last"]
        for fname in list(best[0]):
            i = len(best[0][fname]) - 1
            while i >= 0:
                records = best[0][fname]
                candidate = {**best[0], fname: records[:i] + records[i + 1 :]}
                found = diverges(candidate)
                if found:
                    best = found
                i -= 1
        # Then blank/zero every field the failure does not depend on, so the counterexample
        # shows only the values that matter (bounded, deterministic).
        budget = 60
        specs = {f.name: f for f in contract.inputs}
        for fname, records in list(best[0].items()):
            if specs[fname].framing == "jsonl":
                continue  # free-form calls: blanks would leave the generator's input domain
            schema = specs[fname].schema
            for i in range(len(records)):
                for f in schema.data_fields:
                    if budget <= 0:
                        break
                    current = best[0][fname][i][f.name]
                    simple = " " * f.length if f.kind == "alnum" else Decimal(0).scaleb(-f.scale)
                    if current == simple:
                        continue
                    budget -= 1
                    rec = {**best[0][fname][i], f.name: simple}
                    recs = [*best[0][fname][:i], rec, *best[0][fname][i + 1 :]]
                    try:
                        found = diverges({**best[0], fname: recs})
                    except AnatomyError:
                        found = None  # e.g. the simpler value breaks a key constraint
                    if found:
                        best = found
        case, mismatches, a, b = best
        verdict.equivalent = False
        verdict.counterexample = Counterexample(
            inputs=_plain(case),
            mismatches=mismatches[:MAX_REPORTED_MISMATCHES],
            old=a.summary(),
            new=b.summary(),
        )
    except ContractError as exc:
        verdict.equivalent = False
        verdict.error = str(exc)
    except Flaky as exc:
        verdict.equivalent = False
        verdict.error = (
            f"non-deterministic behaviour: the same input gave different results ({exc})"
        )
    verdict.duration_s = round(time.monotonic() - started, 3)
    return verdict
