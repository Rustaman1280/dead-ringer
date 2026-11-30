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


@app.command()
def run(
    source: Path = typer.Argument(..., exists=True, dir_okay=False, help="COBOL source file"),
    input_file: Path = typer.Option(..., "--input", "-i", exists=True, dir_okay=False),
    copy_dir: list[Path] = typer.Option([], "--copy", "-I", help="Copybook directory"),
    input_name: str = typer.Option("INFILE", help="ASSIGN name of the input file"),
    output_name: str = typer.Option("OUTFILE", help="ASSIGN name of the output file"),
    timeout: float = typer.Option(10.0, help="Seconds before the program is killed"),
    as_json: bool = typer.Option(False, "--json", help="Machine-readable output"),
) -> None:
    """Run a COBOL program in the crypt and print its output file."""
    from deadringer.crypt import CobolCrypt, CryptError

    crypt = CobolCrypt(
        source,
        input_name=input_name,
        output_name=output_name,
        copy_dirs=copy_dir,
        timeout_s=timeout,
    )
    try:
        res = crypt.run(input_file.read_bytes())
    except CryptError as exc:
        _emit(as_json, {"ok": False, "error": type(exc).__name__, "message": str(exc)}, str(exc))
        raise typer.Exit(1) from exc
    payload = {
        "ok": True,
        "crypt": crypt.name,
        "duration_s": round(res.duration_s, 4),
        "isolation": res.isolation,
        "output": res.output.decode("latin-1"),
        "stdout": res.stdout,
    }
    if as_json:
        _emit(True, payload, "")
    else:
        sys.stdout.write(res.output.decode("latin-1"))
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


if __name__ == "__main__":
    app()
