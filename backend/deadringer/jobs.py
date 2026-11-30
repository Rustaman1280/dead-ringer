"""Job store (SQLite) and runner (thread pool) for resurrections and witness runs.

Every progress event is appended to SQLite; the SSE endpoint replays a job's events from
any position, so a browser can reconnect without losing anything.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

JobFn = Callable[[Callable[[dict[str, Any]], None]], dict[str, Any]]

TERMINAL = {"risen", "restless", "failed"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    corpse TEXT NOT NULL,
    kind TEXT NOT NULL,
    params TEXT NOT NULL,
    state TEXT NOT NULL,
    created REAL NOT NULL,
    finished REAL,
    result TEXT
);
CREATE TABLE IF NOT EXISTS events (
    job_id TEXT NOT NULL,
    seq INTEGER NOT NULL,
    ts REAL NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY (job_id, seq)
);
"""


@dataclass
class Job:
    id: str
    corpse: str
    kind: str
    params: dict[str, Any]
    state: str
    created: float
    finished: float | None
    result: dict[str, Any] | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "corpse": self.corpse,
            "kind": self.kind,
            "params": self.params,
            "state": self.state,
            "created": self.created,
            "finished": self.finished,
            "result": self.result,
        }


class JobStore:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._lock = threading.Lock()
        with self._lock:
            self._db.executescript(_SCHEMA)
            # Jobs interrupted by a restart can never finish; mark them.
            self._db.execute(
                "UPDATE jobs SET state='failed', finished=? WHERE state NOT IN "
                "('risen','restless','failed')",
                (time.time(),),
            )

    def create(self, corpse: str, kind: str, params: dict[str, Any]) -> Job:
        job = Job(uuid.uuid4().hex[:12], corpse, kind, params, "queued", time.time(), None, None)
        with self._lock:
            self._db.execute(
                "INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?)",
                (job.id, corpse, kind, json.dumps(params), job.state, job.created, None, None),
            )
        return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            row = self._db.execute(
                "SELECT id,corpse,kind,params,state,created,finished,result FROM jobs WHERE id=?",
                (job_id,),
            ).fetchone()
        if not row:
            return None
        return Job(
            row[0],
            row[1],
            row[2],
            json.loads(row[3]),
            row[4],
            row[5],
            row[6],
            json.loads(row[7]) if row[7] else None,
        )

    def recent(self, limit: int = 20) -> list[Job]:
        with self._lock:
            ids = [
                r[0]
                for r in self._db.execute(
                    "SELECT id FROM jobs ORDER BY created DESC LIMIT ?", (limit,)
                )
            ]
        return [j for i in ids if (j := self.get(i))]

    def count_active(self) -> int:
        with self._lock:
            return self._db.execute(
                "SELECT COUNT(*) FROM jobs WHERE state NOT IN ('risen','restless','failed')"
            ).fetchone()[0]

    def append_event(self, job_id: str, data: dict[str, Any]) -> int:
        with self._lock:
            seq = self._db.execute(
                "SELECT COALESCE(MAX(seq), 0) + 1 FROM events WHERE job_id=?", (job_id,)
            ).fetchone()[0]
            self._db.execute(
                "INSERT INTO events VALUES (?,?,?,?)",
                (job_id, seq, time.time(), json.dumps(data, default=str)),
            )
            # Terminal states are only set by finish(), together with the result, so a reader
            # never sees a finished job without its result.
            if data.get("type") == "state" and data.get("state") not in TERMINAL:
                self._db.execute("UPDATE jobs SET state=? WHERE id=?", (data["state"], job_id))
        return seq

    def events_after(self, job_id: str, after: int) -> list[tuple[int, dict[str, Any]]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT seq, data FROM events WHERE job_id=? AND seq>? ORDER BY seq",
                (job_id, after),
            ).fetchall()
        return [(seq, json.loads(data)) for seq, data in rows]

    def finish(self, job_id: str, state: str, result: dict[str, Any]) -> None:
        with self._lock:
            self._db.execute(
                "UPDATE jobs SET state=?, finished=?, result=? WHERE id=?",
                (state, time.time(), json.dumps(result, default=str), job_id),
            )


class JobRunner:
    def __init__(self, store: JobStore, workers: int = 2):
        self.store = store
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="job")

    def submit(self, job: Job, fn: JobFn) -> None:
        self._pool.submit(self._run, job, fn)

    def _run(self, job: Job, fn: JobFn) -> None:
        def emit(event: dict[str, Any]) -> None:
            self.store.append_event(job.id, event)

        try:
            result = fn(emit)
            state = result.get("state", "risen")
        except Exception as exc:  # a job must never take the server down
            result = {"state": "failed", "error": f"{type(exc).__name__}: {exc}"}
            state = "failed"
        if state not in TERMINAL:
            state = "failed"
        self.store.append_event(job.id, {"type": "state", "state": state})
        self.store.finish(job.id, state, result)

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
