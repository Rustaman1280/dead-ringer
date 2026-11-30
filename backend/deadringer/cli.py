"""The `ringer` command-line interface.

Commands used by Kiro Crew agents accept `--json` and print exactly one JSON object.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import typer

from deadringer import __version__

app = typer.Typer(
    help="Dead Ringer: resurrect dead code, prove it behaves the same.",
    no_args_is_help=True,
)


def _emit(as_json: bool, payload: dict, human: str) -> None:
    typer.echo(json.dumps(payload, sort_keys=True) if as_json else human)


@app.command()
def version() -> None:
    """Print the Dead Ringer version."""
    typer.echo(__version__)


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Run the API server."""
    import uvicorn

    uvicorn.run("deadringer.api:create_app", factory=True, host=host, port=port)


def _named_paths(specs: list[str], default_name: str) -> dict[str, Path]:
    """Parse `NAME=path` (or a bare `path`, mapped to `default_name`)."""
    out: dict[str, Path] = {}
    for spec in specs:
        name, sep, path = spec.partition("=")
        if not sep:
            name, path = default_name, spec
        p = Path(path)
        if not p.is_file():
            raise typer.BadParameter(f"{p} is not a file")
        out[name] = p
    return out


@app.command()
def run(
    source: Path = typer.Argument(..., exists=True, dir_okay=False, help="COBOL source file"),
    inputs: list[str] = typer.Option(
        [], "--input", "-i", help="Input file as NAME=path (bare path means INFILE)"
    ),
    outputs: list[str] = typer.Option(["OUTFILE"], "--output", "-o", help="Output file name"),
    copy_dir: list[Path] = typer.Option([], "--copy", "-I", help="Copybook directory"),
    timeout: float = typer.Option(10.0, help="Seconds before the program is killed"),
    as_json: bool = typer.Option(False, "--json", help="Machine-readable output"),
) -> None:
    """Run a sequential-file COBOL program in the crypt and print its output files."""
    from deadringer.crypt import CobolCrypt, CryptError

    paths = _named_paths(inputs, "INFILE")
    crypt = CobolCrypt(
        source, inputs=list(paths), outputs=outputs, copy_dirs=copy_dir, timeout_s=timeout
    )
    try:
        res = crypt.run({n: p.read_bytes() for n, p in paths.items()})
    except CryptError as exc:
        _emit(as_json, {"ok": False, "error": type(exc).__name__, "message": str(exc)}, str(exc))
        raise typer.Exit(1) from exc
    payload = {
        "ok": True,
        "crypt": crypt.name,
        "duration_s": round(res.duration_s, 4),
        "isolation": res.isolation,
        "outputs": {n: b.decode("latin-1") for n, b in res.outputs.items()},
        "stdout": res.stdout,
    }
    if as_json:
        _emit(True, payload, "")
    else:
        for n, b in res.outputs.items():
            if len(res.outputs) > 1:
                typer.secho(f"== {n}", fg="cyan")
            sys.stdout.write(b.decode("latin-1"))
        typer.secho(
            f"[{crypt.name}] {res.duration_s * 1000:.0f} ms, network isolation: {res.isolation}",
            err=True,
            fg="green",
        )


@app.command()
def anatomy(
    copybook: Path = typer.Argument(..., exists=True, dir_okay=False, help="Copybook file"),
    record: str | None = typer.Option(None, help="01-level record name (default: first)"),
    as_json: bool = typer.Option(False, "--json", help="Machine-readable output"),
) -> None:
    """Dissect a copybook: print the record layout Dead Ringer will generate data for."""
    from deadringer.anatomy import AnatomyError, parse_copybook

    try:
        schema = parse_copybook(copybook.read_text(encoding="latin-1"), record=record)
    except AnatomyError as exc:
        _emit(as_json, {"ok": False, "error": "AnatomyError", "message": str(exc)}, str(exc))
        raise typer.Exit(1) from exc
    if as_json:
        _emit(True, {"ok": True, "schema": schema.to_dict()}, "")
        return
    typer.secho(f"{schema.name}  ({schema.length} bytes)", bold=True)
    typer.echo(f"{'offset':>6}  {'len':>4}  {'pic':<20}  name")
    for f in schema.fields:
        typer.echo(f"{f.offset:>6}  {f.length:>4}  {f.pic():<20}  {f.name}")


def _print_verdict(v) -> None:
    if v.error:
        typer.secho(f"WITNESS ERROR: {v.error}", fg="red", bold=True)
        return
    if v.equivalent:
        typer.secho(f"RISEN. {v.new} is a dead ringer for {v.old}", fg="green", bold=True)
        typer.echo(
            f"  {v.cases_run} generated cases, {v.records_compared} records compared, "
            f"seed {v.seed}, {v.duration_s:.1f}s, network isolation: {v.isolation}"
        )
        return
    typer.secho(f"RESTLESS. {v.new} diverges from {v.old}", fg="red", bold=True)
    typer.echo(f"  found after {v.cases_run} cases (seed {v.seed}), minimal counterexample:")
    cx = v.counterexample
    for fname, records in cx.inputs.items():
        typer.echo(f"  input {fname}: {len(records)} record(s)")
        for r in records:
            typer.echo(
                "    " + ", ".join(f"{k}={val.rstrip() or repr(val)}" for k, val in r.items())
            )
    typer.echo(f"  legacy {cx.old}; port {cx.new}")
    for m in cx.mismatches:
        if m.kind == "value":
            typer.secho(
                f"  {m.file}[{m.record}].{m.field}: legacy={m.old!s}  port={m.new!s}", fg="yellow"
            )
        else:
            typer.secho(f"  {m.kind}: legacy={m.old} port={m.new} {m.file or ''}", fg="yellow")


@app.command()
def verify(
    corpse_dir: Path = typer.Argument(..., exists=True, file_okay=False, help="Corpse folder"),
    port: Path | None = typer.Option(None, exists=True, dir_okay=False, help="Python 3 port"),
    cases: int | None = typer.Option(None, help="Generated cases (default from corpse.toml)"),
    seed: int = typer.Option(0, help="Random seed; the same seed reproduces the same verdict"),
    as_json: bool = typer.Option(False, "--json", help="Machine-readable Verdict"),
) -> None:
    """Witness: prove a port behaves like the legacy program, or show where it does not."""
    from deadringer.corpse import CorpseError, load_corpse
    from deadringer.crypt import CryptError
    from deadringer.witness import verify as run_witness

    try:
        corpse = load_corpse(corpse_dir)
        verdict = run_witness(
            corpse.legacy_crypt(),
            corpse.port_crypt(port),
            corpse.contract(),
            cases=cases or corpse.cases,
            seed=seed,
        )
    except (CorpseError, CryptError) as exc:
        _emit(as_json, {"ok": False, "error": type(exc).__name__, "message": str(exc)}, str(exc))
        raise typer.Exit(2) from exc
    if as_json:
        _emit(True, {"ok": True, "verdict": verdict.to_dict()}, "")
    else:
        _print_verdict(verdict)
    raise typer.Exit(0 if verdict.equivalent else 1)


def _llm(corpse, llm: str | None):
    import os

    from deadringer.llm import provider_from_env

    if llm:
        os.environ["RINGER_LLM"] = llm
    return provider_from_env(corpse.cache_dir)


@app.command()
def excavate(
    corpse_dir: Path = typer.Argument(..., exists=True, file_okay=False, help="Corpse folder"),
    out: Path | None = typer.Option(None, help="Write requirements.md/design.md/spec.json here"),
    llm: str | None = typer.Option(None, help="bedrock | kiro-cli | replay (default: env)"),
    as_json: bool = typer.Option(False, "--json", help="Print the spec as JSON"),
) -> None:
    """Archaeologist: read the legacy program and write a Kiro-format spec."""
    from deadringer.agents import archaeologist
    from deadringer.corpse import load_corpse
    from deadringer.llm import LLMError

    corpse = load_corpse(corpse_dir)
    try:
        spec = archaeologist.excavate(corpse, _llm(corpse, llm))
    except LLMError as exc:
        _emit(as_json, {"ok": False, "error": "LLMError", "message": str(exc)}, str(exc))
        raise typer.Exit(1) from exc
    if out:
        out.mkdir(parents=True, exist_ok=True)
        (out / "spec.json").write_text(spec.to_json())
        (out / "requirements.md").write_text(archaeologist.render_requirements(spec))
        (out / "design.md").write_text(archaeologist.render_design(spec))
    if as_json:
        _emit(True, {"ok": True, "spec": spec.data}, "")
    else:
        typer.echo(archaeologist.render_requirements(spec))


@app.command()
def resurrect(
    corpse_dir: Path = typer.Argument(..., exists=True, file_okay=False, help="Corpse folder"),
    workdir: Path | None = typer.Option(None, help="Where spec, ports and verdicts are written"),
    rounds: int = typer.Option(4, help="Maximum Exorcist rounds"),
    cases: int | None = typer.Option(None, help="Witness cases per round"),
    seed: int = typer.Option(0, help="Witness seed"),
    llm: str | None = typer.Option(None, help="bedrock | kiro-cli | replay (default: env)"),
    as_json: bool = typer.Option(False, "--json", help="Print the result as JSON"),
) -> None:
    """Excavate, exorcise and witness until the port is a dead ringer (or rounds run out)."""
    import time

    from deadringer.corpse import load_corpse
    from deadringer.resurrection import resurrect as run

    corpse = load_corpse(corpse_dir)
    workdir = workdir or Path("var") / "resurrections" / f"{corpse.name}-{int(time.time())}"

    def show(event: dict) -> None:
        if as_json:
            return
        if event["type"] == "state":
            typer.secho(f"[{event['state']}]", fg="magenta", bold=True)
        elif event["type"] == "verdict":
            v = event["verdict"]
            mark = "dead ringer" if v["equivalent"] else "diverges"
            typer.echo(f"  round {event['round']}: {mark} after {v['cases_run']} cases")

    result = run(
        corpse,
        _llm(corpse, llm),
        workdir=workdir,
        max_rounds=rounds,
        cases=cases,
        seed=seed,
        on_event=show,
    )
    if as_json:
        _emit(True, {"ok": result.state == "risen", "result": result.to_dict()}, "")
    else:
        if result.error:
            typer.secho(result.error, fg="red")
        typer.echo(f"{result.state.upper()} in {result.duration_s}s; files in {workdir}")
    raise typer.Exit(0 if result.state == "risen" else 1)


@app.command()
def prompt(
    role: str = typer.Argument(..., help="archaeologist | exorcist | repair"),
    corpse_dir: Path = typer.Argument(..., exists=True, file_okay=False, help="Corpse folder"),
    spec: Path | None = typer.Option(None, exists=True, help="spec.json (exorcist, repair)"),
    port: Path | None = typer.Option(None, exists=True, help="Previous port (repair)"),
    verdict: Path | None = typer.Option(None, exists=True, help="Witness verdict JSON (repair)"),
    as_json: bool = typer.Option(False, "--json", help='{"system": ..., "task": ...}'),
) -> None:
    """Print the exact prompt the backend agents use, for Kiro Crew workers to follow."""
    import json as _json

    from deadringer.agents import archaeologist, exorcist
    from deadringer.agents.prompts import load_prompt, render
    from deadringer.corpse import load_corpse
    from deadringer.witness.engine import Counterexample, Mismatch

    corpse = load_corpse(corpse_dir)
    if role == "archaeologist":
        system, task = archaeologist.build_prompt(corpse)
    elif role in ("exorcist", "repair"):
        if not spec:
            raise typer.BadParameter("--spec is required")
        paragraphs = archaeologist.cobol_paragraphs(
            corpse.program_source.read_text(encoding="latin-1")
        )
        parsed = archaeologist.validate_spec(_json.loads(spec.read_text()), paragraphs)
        system, task = exorcist.build_prompt(corpse, parsed)
        if role == "repair":
            if not (port and verdict):
                raise typer.BadParameter("--port and --verdict are required for repair")
            data = _json.loads(verdict.read_text())
            v = data.get("verdict", data)
            cx_raw = v.get("counterexample")
            if not cx_raw:
                raise typer.BadParameter("the verdict has no counterexample (already risen?)")
            cx = Counterexample(
                inputs=cx_raw["inputs"],
                mismatches=[Mismatch(**m) for m in cx_raw["mismatches"]],
                old=cx_raw["old"],
                new=cx_raw["new"],
            )
            repair_task = render(
                load_prompt("exorcist-repair").task,
                program=parsed.program,
                counterexample=exorcist.describe_counterexample(cx),
                previous=port.read_text().rstrip(),
            )
            task = f"{task}\n\n{repair_task}"
    else:
        raise typer.BadParameter("role must be archaeologist, exorcist or repair")
    if as_json:
        _emit(True, {"ok": True, "role": role, "system": system, "task": task}, "")
    else:
        typer.echo(f"{system}\n\n---\n\n{task}")


@app.command("spec-check")
def spec_check(
    corpse_dir: Path = typer.Argument(..., exists=True, file_okay=False, help="Corpse folder"),
    spec: Path = typer.Argument(..., exists=True, dir_okay=False, help="spec.json to validate"),
    out: Path | None = typer.Option(None, help="Write requirements.md and design.md here"),
    as_json: bool = typer.Option(False, "--json", help="Machine-readable result"),
) -> None:
    """Validate an Archaeologist spec (every rule must cite a real paragraph)."""
    import json as _json

    from deadringer.agents import archaeologist
    from deadringer.corpse import load_corpse

    corpse = load_corpse(corpse_dir)
    paragraphs = archaeologist.cobol_paragraphs(corpse.program_source.read_text(encoding="latin-1"))
    try:
        parsed = archaeologist.validate_spec(
            archaeologist.extract_json(spec.read_text()), paragraphs
        )
    except (archaeologist.SpecError, _json.JSONDecodeError) as exc:
        _emit(as_json, {"ok": False, "error": "SpecError", "message": str(exc)}, str(exc))
        raise typer.Exit(1) from exc
    if out:
        out.mkdir(parents=True, exist_ok=True)
        (out / "requirements.md").write_text(archaeologist.render_requirements(parsed))
        (out / "design.md").write_text(archaeologist.render_design(parsed))
    _emit(
        as_json,
        {"ok": True, "program": parsed.program, "rules": len(parsed.rules)},
        f"valid spec for {parsed.program}: {len(parsed.rules)} rules",
    )


if __name__ == "__main__":
    app()
