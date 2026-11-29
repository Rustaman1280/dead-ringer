from fastapi.testclient import TestClient

from necromancer.api import create_app
from necromancer.settings import Settings


def test_health_reports_ok_and_mode():
    client = TestClient(create_app(Settings(mode="public", static_dir=None)))
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["mode"] == "public"


def test_static_ui_is_served_when_configured(tmp_path):
    (tmp_path / "index.html").write_text("<h1>graveyard</h1>")
    client = TestClient(create_app(Settings(mode="local", static_dir=tmp_path)))
    assert "graveyard" in client.get("/").text
    # API still wins over the static mount.
    assert client.get("/api/health").json()["status"] == "ok"
