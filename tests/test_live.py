import math

import pytest
from fastapi.testclient import TestClient

from backend.live_state import compute_airpods, make_sample, state
from backend.main import app

client = TestClient(app)
H = {"Authorization": "Bearer test"}


def raw(t, a=0.0, q=(0, 0, 0, 1)):
    return {"t": t, "ax": a, "ay": 0.0, "az": 0.0, "rx": 0, "ry": 0, "rz": 0,
            "qx": q[0], "qy": q[1], "qz": q[2], "qw": q[3]}


def series(t0, secs, a, hz=50, q=(0, 0, 0, 1)):
    return [make_sample(i + 1, raw(t0 + i / hz, a * (1 if i % 2 else -1), q))
            for i in range(int(secs * hz))]


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    monkeypatch.setenv("INGEST_TOKEN", "test")
    state.reset()


def test_valid_batch_accepted():
    r = client.post("/ingest/motion", headers=H,
                    json={"device": "d", "samples": [raw(1.0), raw(1.02)]})
    assert r.status_code == 200 and r.json() == {"accepted": 2}


def test_wrong_or_missing_token_401():
    body = {"device": "d", "samples": [raw(1.0)]}
    assert client.post("/ingest/motion", json=body,
                       headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.post("/ingest/motion", json=body).status_code == 401


def test_unset_token_503(monkeypatch):
    monkeypatch.delenv("INGEST_TOKEN")
    r = client.post("/ingest/status", headers=H, json={"device": "d", "connected": True})
    assert r.status_code == 503


def test_too_many_samples_422():
    r = client.post("/ingest/motion", headers=H,
                    json={"device": "d", "samples": [raw(1.0)] * 501})
    assert r.status_code == 422


def test_hr_range_and_ok():
    assert client.post("/live/hr", json={"bpm": 29, "source": "manual"}).status_code == 422
    assert client.post("/live/hr", json={"bpm": 221, "source": "manual"}).status_code == 422
    assert client.post("/live/hr", json={"bpm": 65, "source": "manual"}).json() == {"ok": True}
    assert state.snapshot(__import__("time").time())["hr"]["bpm"] == 65


def test_status_false_disconnects():
    client.post("/ingest/motion", headers=H, json={"device": "d", "samples": [raw(100.0)]})
    client.post("/ingest/status", headers=H, json={"device": "d", "connected": False})
    assert state.snapshot(100.1)["airpods"]["connected"] is False


def test_snapshot_still():
    s = series(100.0, 5, 0.001)
    a = compute_airpods(s, s[-1]["t"], True, None)
    assert a["state"] == "still" and a["connected"] is True
    assert a["rate_hz"] == pytest.approx(50.0, rel=0.02)
    assert a["activity_g"] == pytest.approx(0.001, rel=0.01)
    assert a["still_seconds"] == pytest.approx(4.98, abs=0.1)
    assert len(a["recent"]) == 10


def test_snapshot_moving_and_euler():
    q = (0.0, math.sin(math.radians(15)), 0.0, math.cos(math.radians(15)))  # 30 deg about y
    s = series(100.0, 3, 0.2, q=q)
    a = compute_airpods(s, s[-1]["t"], True, None)
    assert a["state"] == "moving" and a["still_seconds"] == 0.0
    assert a["activity_g"] == pytest.approx(0.2, rel=0.01)
    assert a["pitch_deg"] == pytest.approx(30.0, abs=0.1)
    assert abs(a["roll_deg"]) < 0.1 and abs(a["yaw_deg"]) < 0.1


def test_no_data_after_2s():
    s = series(100.0, 2, 0.001)
    a = compute_airpods(s, s[-1]["t"] + 2.5, True, None)
    assert a["state"] == "no_data" and a["connected"] is False and a["recent"] == []
    assert compute_airpods([], 100.0, True, None)["state"] == "no_data"
