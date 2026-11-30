import json
import shutil
import time

import pytest
from fastapi.testclient import TestClient

from deadringer.api import create_app
from deadringer.settings import Settings
from tests.conftest import FIXTURES, requires_cobc


@pytest.fixture
def corpses_dir(tmp_path):
    d = tmp_path / "corpses"
    shutil.copytree(FIXTURES / "corpses" / "interest", d / "interest")
    return d


def make_client(tmp_path, corpses_dir, mode="local", **kw):
    settings = Settings(
        mode=mode, static_dir=None, data_dir=tmp_path / "data", corpses_dir=corpses_dir, **kw
    )
    return TestClient(create_app(settings))


def wait(client, job_id, timeout=120):
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["state"] in ("risen", "restless", "failed"):
            return job
        time.sleep(0.2)
    raise AssertionError("job did not finish")


def sse(client, job_id):
    events = []
    with client.stream("GET", f"/api/jobs/{job_id}/events") as resp:
        assert resp.headers["content-type"].startswith("text/event-stream")
        for line in resp.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    return events


def test_lists_corpses(tmp_path, corpses_dir):
    client = make_client(tmp_path, corpses_dir)
    [c] = client.get("/api/corpses").json()
    assert c["name"] == "interest"
    detail = client.get("/api/corpses/interest").json()
    assert "CALC-PARA" in detail["source"]
    assert {p["name"] for p in detail["ports"]} == {"good", "float_round"}
    assert client.get("/api/corpses/nope").status_code == 404


def test_rejects_path_traversal_in_port(tmp_path, corpses_dir):
    client = make_client(tmp_path, corpses_dir)
    r = client.post("/api/jobs", json={"corpse": "interest", "port": "../../etc/passwd"})
    assert r.status_code in (400, 422)


@requires_cobc
def test_witness_job_streams_events_and_issues_certificate(tmp_path, corpses_dir):
    client = make_client(tmp_path, corpses_dir)
    job = client.post("/api/jobs", json={"corpse": "interest", "cases": 30}).json()
    events = sse(client, job["id"])
    states = [e["state"] for e in events if e.get("type") == "state"]
    assert states == ["transcribing", "witnessing", "risen"]
    assert any(e.get("type") == "progress" for e in events)
    assert events[-1] == {"state": "risen"}  # the `end` event
    done = wait(client, job["id"])
    assert done["result"]["verdict"]["equivalent"] is True
    cert = client.get(f"/api/jobs/{job['id']}/certificate")
    assert "Certificate of Resurrection" in cert.text
    md = client.get(f"/api/jobs/{job['id']}/certificate?format=md").text
    assert "ringer verify corpses/interest --seed 0 --cases 30" in md


@requires_cobc
def test_buggy_port_ends_restless(tmp_path, corpses_dir):
    client = make_client(tmp_path, corpses_dir)
    job = client.post(
        "/api/jobs", json={"corpse": "interest", "port": "float_round", "cases": 300, "seed": 1}
    ).json()
    done = wait(client, job["id"], timeout=300)
    assert done["state"] == "restless"
    assert done["result"]["verdict"]["counterexample"]["mismatches"]


def test_public_mode_caps_cases_and_rate_limits(tmp_path, corpses_dir):
    client = make_client(tmp_path, corpses_dir, mode="public", jobs_per_minute_per_client=1)
    first = client.post("/api/jobs", json={"corpse": "interest", "cases": 5000})
    assert first.status_code == 202
    assert first.json()["params"]["cases"] == 300
    assert client.post("/api/jobs", json={"corpse": "interest"}).status_code == 429


def test_public_resurrection_never_calls_a_model(tmp_path, corpses_dir, monkeypatch):
    monkeypatch.setenv("RINGER_LLM", "bedrock")
    client = make_client(tmp_path, corpses_dir, mode="public")
    job = client.post("/api/jobs", json={"corpse": "interest", "kind": "resurrect"}).json()
    done = wait(client, job["id"])
    assert done["state"] == "restless"
    assert "replay" in done["result"]["error"]
