from fastapi.testclient import TestClient

from walkie import __version__
from walkie.api.app import create_app


def test_health_and_state():
    client = TestClient(create_app(lambda: {"state": "idle", "model": "gemma4-e2b"}))

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "version": __version__}

    state = client.get("/api/state")
    assert state.status_code == 200
    assert state.json() == {"state": "idle", "model": "gemma4-e2b"}
