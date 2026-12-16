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
