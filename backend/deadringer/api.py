"""HTTP API. In the Docker image it also serves the built frontend.

Endpoints
  GET  /api/health
  GET  /api/corpses                      curated corpses
  GET  /api/corpses/{name}               sources, layouts, ports, exhumation notes
  POST /api/jobs                         start a witness run or a resurrection
  GET  /api/jobs/{id}                    job state and result
  GET  /api/jobs/{id}/events             Server-Sent Events (replayable via Last-Event-ID)
  GET  /api/jobs/{id}/certificate        proof certificate (Markdown or HTML)
"""

from __future__ import annotations

import ast
import asyncio
import json
import re
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from deadringer import __version__
from deadringer.corpse import Corpse, CorpseError, list_corpses
from deadringer.jobs import TERMINAL, JobRunner, JobStore
from deadringer.settings import Settings, load_settings

_PORT_NAME = re.compile(r"^[a-z0-9_]+$")


class JobRequest(BaseModel):
    corpse: str = Field(max_length=64)
    kind: Literal["witness", "resurrect"] = "witness"
    port: str | None = Field(default=None, max_length=64)
    cases: int | None = Field(default=None, ge=1, le=5000)
    seed: int = Field(default=0, ge=0, le=2**31)


class RateLimiter:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, client: str) -> bool:
        now = time.monotonic()
        hits = self._hits[client]
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= self.per_minute:
            return False
        hits.append(now)
        return True


def _client_ip(request: Request) -> str:
    """The visitor's address for rate limiting. Forwarding headers are trusted only when the
    connection comes from a local reverse proxy (nginx), never from the internet directly."""
    peer = request.client.host if request.client else "unknown"
    if peer in ("127.0.0.1", "::1"):
        forwarded = (
            request.headers.get("cf-connecting-ip")
            or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        )
        if forwarded:
            return forwarded
    return peer


def _ports(corpse: Corpse) -> list[dict[str, Any]]:
    port_dir = corpse.root / "port"
    ports = []
    for p in sorted(port_dir.glob("*.py")) if port_dir.is_dir() else []:
        source = p.read_text()
        try:
            doc = (ast.get_docstring(ast.parse(source)) or "").strip().splitlines()
        except SyntaxError:
            doc = []
        ports.append(
            {
                "name": p.stem,
                "default": corpse.port is not None and p.resolve() == corpse.port.resolve(),
                "summary": doc[0] if doc else "",
                "source": source,
            }
        )
    return ports


def _corpse_summary(c: Corpse) -> dict[str, Any]:
    return {
        "name": c.name,
        "title": c.title,
        "language": c.language,
        "summary": c.summary,
        "program": c.program_source.stem,
        "origin": c.origin,
        "cases": c.cases,
        "outputs": [
            {"name": d.name, "fields": [f.name for f in d.schema.data_fields]} for d in c.outputs
        ],
    }


def _layout(d) -> dict[str, Any]:
    return {
        **d.schema.to_dict(),
        "record": d.schema.name,
        "name": d.name,
        "indexed": bool(d.indexed),
    }


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    store = JobStore(settings.data_dir / "jobs.sqlite3")
    runner = JobRunner(store, workers=settings.workers)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        runner.shutdown()

    app = FastAPI(title="Dead Ringer", version=__version__, lifespan=lifespan)
    limiter = RateLimiter(settings.jobs_per_minute_per_client)
    app.state.store = store
    app.state.runner = runner

    def corpses() -> dict[str, Corpse]:
        return {c.name: c for c in list_corpses(settings.corpses_dir)}

    def get_corpse(name: str) -> Corpse:
        found = corpses().get(name)
        if not found:
            raise HTTPException(404, f"no corpse named {name!r}")
        return found

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__, "mode": settings.mode}

    @app.get("/api/corpses")
    def list_all() -> list[dict[str, Any]]:
        return [_corpse_summary(c) for c in corpses().values()]

    @app.get("/api/corpses/{name}")
    def detail(name: str) -> dict[str, Any]:
        c = get_corpse(name)
        notes = c.root / "ADAPTATION.md"
        return {
            **_corpse_summary(c),
            "source": c.program_source.read_text(encoding="latin-1"),
            "adapters": [
                {"name": p.name, "source": p.read_text(encoding="latin-1")}
                for p in [c.source, *c.extra_sources]
                if p != c.program_source
            ],
            "inputs": [_layout(d) for d in c.inputs],
            "output_layouts": [_layout(d) for d in c.outputs],
            "ports": _ports(c),
            "notes": notes.read_text() if notes.exists() else "",
            "spec": spec.read_text()
            if (spec := c.root / "excavated" / "requirements.md").exists()
            else "",
            # A recorded agent run exists, so "Resurrect" works even in the public demo.
            "has_recording": c.cache_dir.is_dir() and any(c.cache_dir.glob("*.json")),
            "public": settings.public,
        }

    @app.post("/api/jobs", status_code=202)
    def create_job(req: JobRequest, request: Request) -> dict[str, Any]:
        corpse = get_corpse(req.corpse)
        client = _client_ip(request)
        if not limiter.allow(client):
            raise HTTPException(429, "the dead need rest: too many jobs, try again in a minute")
        if store.count_active() >= settings.max_active_jobs:
            raise HTTPException(429, "the crypt is busy: other resurrections are running")
        cases = req.cases or corpse.cases
        if settings.public:
            cases = min(cases, settings.max_cases)

        port_path: Path | None = None
        if req.port:
            if not _PORT_NAME.match(req.port):
                raise HTTPException(400, "invalid port name")
            port_path = corpse.root / "port" / f"{req.port}.py"
            if not port_path.is_file():
                raise HTTPException(404, f"no port named {req.port!r}")

        params = {"port": req.port, "cases": cases, "seed": req.seed}
        job = store.create(corpse.name, req.kind, params)

        if req.kind == "witness":

            def fn(emit):
                return _witness_job(corpse, port_path, cases, req.seed, emit)
        else:

            def fn(emit):
                return _resurrect_job(corpse, settings, job.id, cases, req.seed, emit)

        runner.submit(job, fn)
        return job.to_dict()

    @app.get("/api/jobs")
    def recent_jobs() -> list[dict[str, Any]]:
        return [{k: v for k, v in j.to_dict().items() if k != "result"} for j in store.recent()]

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        job = store.get(job_id)
        if not job:
            raise HTTPException(404, "no such job")
        return job.to_dict()

    @app.get("/api/jobs/{job_id}/events")
    async def job_events(job_id: str, request: Request) -> StreamingResponse:
        if not store.get(job_id):
            raise HTTPException(404, "no such job")
        try:
            last = int(request.headers.get("last-event-id", "0"))
        except ValueError:
            last = 0

        async def stream():
            nonlocal last
            idle = 0.0
            while True:
                if await request.is_disconnected():
                    return
                events = store.events_after(job_id, last)
                for seq, data in events:
                    last = seq
                    kind = data.get("type", "message")
                    yield f"id: {seq}\nevent: {kind}\ndata: {json.dumps(data)}\n\n"
                job = store.get(job_id)
                if job and job.finished is not None and not store.events_after(job_id, last):
                    yield f"event: end\ndata: {json.dumps({'state': job.state})}\n\n"
                    return
                if not events:
                    idle += 0.25
                    if idle >= 15:  # keep proxies from closing the connection
                        idle = 0
                        yield ": keep-alive\n\n"
                await asyncio.sleep(0.25)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/jobs/{job_id}/certificate")
    def certificate(job_id: str, format: Literal["md", "html"] = "html"):
        from deadringer.certificate import render_html, render_markdown

        job = store.get(job_id)
        if not job or job.state not in TERMINAL or not job.result:
            raise HTTPException(404, "no finished job with that id")
        corpse = get_corpse(job.corpse)
        if format == "md":
            return PlainTextResponse(
                render_markdown(job, corpse),
                media_type="text/markdown",
                headers={"Content-Disposition": f'attachment; filename="certificate-{job.id}.md"'},
            )
        return HTMLResponse(render_html(job, corpse))

    # Mounted last so /api/* routes take precedence.
    if settings.static_dir and settings.static_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="ui")

    return app


# --- job bodies -------------------------------------------------------------------------


def _witness_job(corpse: Corpse, port: Path | None, cases: int, seed: int, emit) -> dict[str, Any]:
    from deadringer.witness import verify

    emit({"type": "state", "state": "transcribing"})
    legacy = corpse.legacy_crypt()
    if hasattr(legacy, "compile"):
        legacy.compile()
    emit({"type": "state", "state": "witnessing", "round": 1})
    new = corpse.port_crypt(port)
    emit({"type": "port", "round": 1, "name": new.name})
    verdict = verify(
        legacy,
        new,
        corpse.contract(),
        cases=cases,
        seed=seed,
        on_progress=lambda p: emit({"type": "progress", "round": 1, **p}),
    )
    emit({"type": "verdict", "round": 1, "verdict": verdict.to_dict()})
    state = "risen" if verdict.equivalent else "restless"
    return {
        "state": state,
        "verdict": verdict.to_dict(),
        "port": new.name,
        "port_sha": _sha_file(port or corpse.port),
        "legacy_sha": _sha_file(corpse.program_source),
    }


def _resurrect_job(
    corpse: Corpse, settings: Settings, job_id: str, cases: int, seed: int, emit
) -> dict[str, Any]:
    from deadringer.llm import provider_from_env
    from deadringer.resurrection import resurrect

    # The public demo never calls a model: it replays the answers recorded in the corpse.
    llm = provider_from_env(corpse.cache_dir, "replay" if settings.public else None)
    result = resurrect(
        corpse,
        llm,
        workdir=settings.data_dir / "resurrections" / job_id,
        cases=cases,
        seed=seed,
        on_event=emit,
    )
    out = result.to_dict()
    final = result.final_verdict
    out["verdict"] = final.to_dict() if final else None
    out["legacy_sha"] = _sha_file(corpse.program_source)
    if result.port:
        import hashlib

        out["port_sha"] = hashlib.sha256(result.port.encode()).hexdigest()
        out["port_source"] = result.port
    return out


def _sha_file(path: Path | None) -> str | None:
    import hashlib

    if path is None or not Path(path).exists():
        return None
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


__all__ = ["CorpseError", "create_app"]
