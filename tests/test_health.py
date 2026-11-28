from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_health_ok():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "cloud_ai_configured" in body


def test_health_never_leaks_secrets(monkeypatch):
    monkeypatch.setenv("HACKATHON_AI_KEY", "super-secret")
    assert "super-secret" not in client.get("/health").text
