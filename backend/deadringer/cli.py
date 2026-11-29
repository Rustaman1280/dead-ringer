"""The `ringer` command-line interface. Subcommands are added task by task."""

import typer

from deadringer import __version__

app = typer.Typer(help="Dead Ringer: resurrect dead code, prove it behaves the same.")


@app.command()
def version() -> None:
    """Print the Dead Ringer version."""
    typer.echo(__version__)


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Run the API server."""
    import uvicorn

    uvicorn.run("deadringer.api:create_app", factory=True, host=host, port=port)


if __name__ == "__main__":
    app()
