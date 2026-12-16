from pathlib import Path

from fastapi.testclient import TestClient

from walkie import __version__
from walkie.api.app import create_app
from walkie.hw.base import InputEvent


def test_health_and_state():
    client = TestClient(create_app(lambda: {"state": "idle", "model": "gemma4-e2b"}))

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "version": __version__}

    state = client.get("/api/state")
    assert state.status_code == 200
    assert state.json() == {"state": "idle", "model": "gemma4-e2b"}


def test_input_endpoint_forwards_events():
    seen: list[InputEvent] = []
    client = TestClient(create_app(lambda: {"state": "idle"}, submit_input=seen.append))

    response = client.post("/api/input", json={"kind": "ptt_press"})
    assert response.status_code == 200
    assert response.json() == {"status": "accepted", "kind": "ptt_press"}
    assert seen == [InputEvent("ptt_press")]

    bad = client.post("/api/input", json={"kind": "bogus"})
    assert bad.status_code == 400


def test_input_endpoint_is_disabled_without_submit_callback():
    client = TestClient(create_app(lambda: {"state": "idle"}))
    response = client.post("/api/input", json={"kind": "ptt_press"})
    assert response.status_code == 503


def test_static_panel_is_served_when_built(tmp_path: Path):
    (tmp_path / "index.html").write_text("<h1>panel</h1>", encoding="utf-8")
    client = TestClient(create_app(lambda: {"state": "idle"}, static_dir=tmp_path))
    assert client.get("/").text == "<h1>panel</h1>"
    assert client.get("/api/health").status_code == 200
