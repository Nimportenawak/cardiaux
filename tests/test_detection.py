import pytest
from fastapi.testclient import TestClient

from backend.live_state import state
from backend.main import app

client = TestClient(app)
H = {"Authorization": "Bearer test"}


def raw(t):
    return {"t": t, "ax": 0.1, "ay": 0.0, "az": 0.0, "rx": 0, "ry": 0, "rz": 0,
            "qx": 0, "qy": 0, "qz": 0, "qw": 1}


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    monkeypatch.setenv("INGEST_TOKEN", "test")
    state.reset()


def status(st, now, name="AirPods Pro", rate=0):
    state.set_status(st, name, rate, now)


def detect(now):
    return state.snapshot(now)["airpods"]["detect"]


def feed(*ts):
    state.add_samples([raw(t) for t in ts])


def test_no_app_when_nothing_received():
    d = detect(100.0)
    assert d["state"] == "no_app" and d["message"] == "Open the Cardiaux app on your Mac"
    assert d["device_name"] is None
    assert state.snapshot(100.0)["airpods"]["connected"] is False


def test_no_airpods():
    status("no_airpods", 100.0, name=None)
    d = detect(100.5)
    assert d["state"] == "no_airpods" and d["message"] == "Connect your AirPods to this Mac"


def test_not_supported():
    status("not_supported", 100.0)
    d = detect(100.5)
    assert d["state"] == "not_supported" and d["message"] == "These headphones have no motion sensor"
    assert d["device_name"] == "AirPods Pro"


def test_not_in_ears():
    status("not_in_ears", 100.0)
    d = detect(100.5)
    assert d["state"] == "not_in_ears" and d["message"] == "Put your AirPods in"


def test_streaming_and_connected():
    feed(100.0, 100.02, 100.04)
    snap = state.snapshot(100.5)["airpods"]
    assert snap["detect"]["state"] == "streaming"
    assert snap["detect"]["message"] == "AirPods connected"
    assert snap["connected"] is True


def test_fresh_samples_override_app_state():
    status("no_airpods", 100.0)
    feed(100.0, 100.02)
    assert detect(100.5)["state"] == "streaming"


def test_stale_samples_fall_back_to_app_state():
    status("not_in_ears", 100.0)
    feed(100.0, 100.02)
    assert detect(100.5)["state"] == "streaming"
    status("not_in_ears", 102.0)
    d = detect(102.1)
    assert d["state"] == "not_in_ears"
    assert state.snapshot(102.1)["airpods"]["connected"] is False


def test_transitions_and_since():
    assert detect(100.0)["state"] == "no_app"
    status("no_airpods", 101.0)
    d = detect(101.1)
    assert d["state"] == "no_airpods" and d["since"] == 101.1
    assert detect(101.5)["since"] == 101.1  # unchanged state keeps its time
    status("not_in_ears", 102.0)
    assert detect(102.1)["state"] == "not_in_ears"
    feed(103.0, 103.02)
    d = detect(103.1)
    assert d["state"] == "streaming" and d["since"] == 103.1
    # app goes away: status and samples older than 4 s
    assert detect(108.0)["state"] == "no_app"


def test_stale_status_is_no_app():
    status("no_airpods", 100.0)
    assert detect(103.9)["state"] == "no_airpods"
    assert detect(104.5)["state"] == "no_app"


def test_new_body_accepted_via_http():
    import time
    r = client.post("/ingest/status", headers=H, json={
        "device": "airpods-pro-2", "app": "cardiaux-mac", "state": "not_in_ears",
        "device_name": "Hugo's AirPods Pro", "rate_hz": 0, "motion_active": False})
    assert r.status_code == 200 and r.json() == {"ok": True}
    d = state.snapshot(time.time())["airpods"]["detect"]
    assert d["state"] == "not_in_ears" and d["device_name"] == "Hugo's AirPods Pro"


def test_bad_state_rejected():
    r = client.post("/ingest/status", headers=H, json={"device": "d", "state": "no_app"})
    assert r.status_code == 422
    assert client.post("/ingest/status", headers=H, json={"device": "d"}).status_code == 422


def test_old_body_still_accepted():
    import time
    r = client.post("/ingest/status", headers=H, json={"device": "d", "connected": False})
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert state.snapshot(time.time())["airpods"]["detect"]["state"] == "no_airpods"
    r = client.post("/ingest/status", headers=H, json={"device": "d", "connected": True})
    assert r.status_code == 200
    assert state.snapshot(time.time())["airpods"]["detect"]["state"] == "not_in_ears"


def test_recently_streaming_then_gone_says_put_back_in():
    from backend.live_state import LiveState
    st = LiveState()
    t = 1000.0
    st.add_samples([{"t": t, "ax": 0, "ay": 0, "az": 0, "rx": 0, "ry": 0, "rz": 0, "qx": 0, "qy": 0, "qz": 0, "qw": 1}])
    st.set_status("streaming", "AirPods Pro", 50, t)
    assert st.snapshot(t + 0.5)["airpods"]["detect"]["state"] == "streaming"
    st.set_status("no_airpods", "MacBook Air Speakers", 0, t + 3)
    d = st.snapshot(t + 3.5)["airpods"]["detect"]
    assert d["state"] == "no_airpods" and d["message"] == "Put your AirPods back in"
    # long after, the plain "connect" message comes back
    st.set_status("no_airpods", "MacBook Air Speakers", 0, t + 300)
    assert st.snapshot(t + 300.5)["airpods"]["detect"]["message"] == "Connect your AirPods to this Mac"


def test_streaming_shows_airpods_name_even_if_output_name_lags():
    from backend.live_state import LiveState
    st = LiveState()
    t = 2000.0
    st.set_status("no_airpods", "MacBook Air Speakers", 0, t - 1)
    st.add_samples([{"t": t, "ax": 0, "ay": 0, "az": 0, "rx": 0, "ry": 0, "rz": 0, "qx": 0, "qy": 0, "qz": 0, "qw": 1}])
    d = st.snapshot(t + 0.3)["airpods"]["detect"]
    assert d["state"] == "streaming" and d["device_name"] == "AirPods"
