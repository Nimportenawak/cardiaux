from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from backend import heart_score as h
from backend.main import app


def synth(resting=58, last3=None, days=40, end=date(2025, 10, 22), night_drop=0.13, noise=0):
    """Synthetic person: resting HR alternating +-noise, optional list of the last 3 days' resting values."""
    last3 = last3 or [None] * 3
    epochs = {}
    for i in range(days, -1, -1):
        d = end - timedelta(days=i)
        base = last3[2 - i] if i <= 2 and last3[2 - i] else resting + (noise if i % 2 else -noise)
        pts = []
        for k in range(96):
            hr = base + (8 if 8 <= k / 4 < 20 else 0)
            if k / 4 < 6:
                hr = base + 8 * (1 - night_drop * 8 / 1.0 * 0) - 0
                hr = round((base + 8) * (1 - night_drop))
            pts.append((datetime(d.year, d.month, d.day) + timedelta(minutes=15 * k), int(hr)))
        # make the resting hour exactly `base`
        pts[40] = (pts[40][0], base)
        for j in range(41, 44):
            pts[j] = (pts[j][0], base)
        epochs[d.isoformat()] = pts
    return {"source": "simulated", "epochs": epochs, "daily_resting": {}}


def run(profile=None, **kw):
    return h.compute("X", "2025-10-22", profile or {"name": "X", "flags": {}, "risk": {}}, synth(**kw))


def test_tom_red_over_2_5_spreads():
    r = TestClient(app).get("/checkin").json()
    assert r["colour"] == "red" and r["rule"] == "over_2_5_spreads_3_days"
    assert r["risk_tier"] == "higher" and r["should_book"] is True
    assert r["person"]["id"] == "U0117" and len(r["parts"]) == 3 and r["last24h"]


def test_calm_date_not_red():
    r = TestClient(app).get("/checkin?date=2025-09-10").json()
    assert r["colour"] in ("green", "amber")


def test_beta_blocker_shifts_level_bands():
    base = run(resting=72, last3=[72] * 3)
    bb = run({"flags": {"beta_blocker": True}}, resting=72, last3=[72] * 3)
    lost = lambda r: next(p["lost"] for p in r["parts"] if p["id"] == "level")
    assert lost(base) == 12 and lost(bb) == 22


def test_heart_failure_tightens():
    kw = dict(resting=58, last3=[68, 68, 68], noise=3)  # +10 bpm = about 2.25 spreads
    assert run(**kw)["rule"] != "over_2_spreads_2_days"
    r = run({"flags": {"heart_failure": True}}, **kw)
    assert r["colour"] == "red" and r["rule"] == "over_2_spreads_2_days"
    assert run(**kw)["rule"] != "over_2_5_spreads_3_days"


def test_flat_person_green():
    r = run()
    assert r["colour"] == "green" and r["score"] >= 75


def test_tachycardia_red():
    r = run(resting=60, last3=[60, 60, 125])
    assert r["colour"] == "red" and r["rule"] == "tachycardia"


def test_missing_data_no_verdict():
    r = h.compute("X", "2025-10-22", {}, {"source": "simulated", "epochs": {}, "daily_resting": {}})
    assert r["colour"] == "no_verdict" and r["score"] is None


def test_simulated_fallback(monkeypatch, tmp_path):
    from backend import thryve
    monkeypatch.setenv("THRYVE_DIR", str(tmp_path / "missing"))
    thryve.load_person.cache_clear()
    try:
        r = TestClient(app).get("/checkin").json()
        assert r["person"]["source"] == "simulated" and r["colour"] == "red"
    finally:
        thryve.load_person.cache_clear()
