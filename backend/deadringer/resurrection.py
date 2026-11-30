"""The resurrection loop: excavate -> exorcise -> witness -> (repair -> witness)* .

Ends `risen` when the Witness finds no divergence, or `restless` after `max_rounds`.
Progress is reported through `on_event`, which the API turns into SSE events.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from deadringer.agents import archaeologist, exorcist
from deadringer.agents.archaeologist import Spec
from deadringer.agents.exorcist import PortError
from deadringer.corpse import Corpse
from deadringer.crypt import CryptError
from deadringer.llm import LLMError, LLMProvider
from deadringer.witness import Verdict, verify

State = Literal["excavating", "transcribing", "exorcising", "witnessing", "risen", "restless"]
EventFn = Callable[[dict[str, Any]], None]


@dataclass
class Round:
    number: int
    port_sha: str
    verdict: Verdict | None = None
    error: str | None = None


@dataclass
class Resurrection:
    corpse: str
    state: State = "excavating"
    spec: Spec | None = None
    rounds: list[Round] = field(default_factory=list)
    port: str | None = None
    error: str | None = None
    duration_s: float = 0.0

    @property
    def final_verdict(self) -> Verdict | None:
        return self.rounds[-1].verdict if self.rounds else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "corpse": self.corpse,
            "state": self.state,
            "error": self.error,
            "duration_s": self.duration_s,
            "spec": self.spec.data if self.spec else None,
            "rounds": [
                {
                    "number": r.number,
                    "port_sha": r.port_sha,
                    "error": r.error,
                    "verdict": r.verdict.to_dict() if r.verdict else None,
                }
                for r in self.rounds
            ],
        }


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def resurrect(
    corpse: Corpse,
    llm: LLMProvider,
    *,
    workdir: Path,
    max_rounds: int = 4,
    cases: int | None = None,
    seed: int = 0,
    on_event: EventFn | None = None,
) -> Resurrection:
    started = time.monotonic()
    workdir.mkdir(parents=True, exist_ok=True)
    result = Resurrection(corpse=corpse.name)

    def emit(kind: str, **data: Any) -> None:
        if on_event:
            on_event({"type": kind, "corpse": corpse.name, **data})

    def set_state(state: State, **data: Any) -> None:
        result.state = state
        emit("state", state=state, **data)

    try:
        set_state("excavating")
        spec = archaeologist.excavate(corpse, llm)
        result.spec = spec
        (workdir / "spec.json").write_text(spec.to_json())
        (workdir / "requirements.md").write_text(archaeologist.render_requirements(spec))
        (workdir / "design.md").write_text(archaeologist.render_design(spec))
        emit("spec", rules=len(spec.rules), program=spec.program)

        set_state("transcribing")
        legacy = corpse.legacy_crypt()
        if hasattr(legacy, "compile"):
            legacy.compile()  # surface compile problems before spending model calls

        set_state("exorcising", round=1)
        port_src = exorcist.exorcise(corpse, spec, llm)
        for number in range(1, max_rounds + 1):
            port_path = workdir / f"port_round{number}.py"
            port_path.write_text(port_src)
            rnd = Round(number=number, port_sha=_sha(port_src))
            result.rounds.append(rnd)
            result.port = port_src
            emit("port", round=number, sha=rnd.port_sha, lines=port_src.count("\n"))

            set_state("witnessing", round=number)
            verdict = verify(
                legacy,
                corpse.port_crypt(port_path),
                corpse.contract(),
                cases=cases or corpse.cases,
                seed=seed,
                on_progress=lambda p, n=number: emit("progress", round=n, **p),
            )
            rnd.verdict = verdict
            emit("verdict", round=number, verdict=verdict.to_dict())
            if verdict.equivalent:
                (workdir / "port.py").write_text(port_src)
                set_state("risen", round=number)
                break
            if verdict.error or number == max_rounds:
                set_state("restless", round=number)
                break
            set_state("exorcising", round=number + 1)
            try:
                port_src = exorcist.repair(corpse, spec, llm, port_src, verdict.counterexample)
            except PortError as exc:
                rnd.error = str(exc)
                set_state("restless", round=number)
                break
    except (LLMError, PortError, CryptError) as exc:
        result.error = f"{type(exc).__name__}: {exc}"
        set_state("restless", error=result.error)
    result.duration_s = round(time.monotonic() - started, 2)
    (workdir / "resurrection.json").write_text(json.dumps(result.to_dict(), indent=1, default=str))
    return result
