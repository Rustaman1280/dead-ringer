"""HTTP API. In the Docker image it also serves the built frontend."""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from necromancer import __version__
from necromancer.settings import Settings, load_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    app = FastAPI(title="Necromancer", version=__version__)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__, "mode": settings.mode}

    # Mounted last so /api/* routes take precedence.
    if settings.static_dir and settings.static_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="ui")

    return app
