import math

import numpy as np

from backend.hr_estimator import FS, HREstimator, estimate_window


def _synthetic(bpm: float, seconds: float = 12.0, motion_g: float = 0.0, seed: int = 0) -> list:
    """Heartbeat-like bursts (12 Hz carrier, gated at the beat rate) on all gyro axes."""
    rng = np.random.default_rng(seed)
    t = np.arange(0, seconds, 1 / FS)
    phase = (t * bpm / 60.0) % 1.0
    burst = np.exp(-((phase - 0.1) ** 2) / 0.002) * np.sin(2 * math.pi * 12 * t)
    out = []
    for i, ti in enumerate(t):
        n = rng.normal(0, 0.05, 6)
        wobble = motion_g * math.sin(2 * math.pi * 1.3 * ti)
        out.append({"t": 1000.0 + ti, "ax": 0.001 * n[0] + wobble, "ay": 0.001 * n[1],
                    "az": 0.001 * n[2], "rx": burst[i] + n[3], "ry": burst[i] + n[4],
                    "rz": burst[i] + n[5]})
    return out


def _matrix(samples):
    return np.array([[s[c] for c in ("ax", "ay", "az", "rx", "ry", "rz")] for s in samples])


def test_window_estimate_recovers_synthetic_bpm():
    r = estimate_window(_matrix(_synthetic(66))[: int(10 * FS)])
    assert abs(r["ry"] - 66) <= 3
    assert abs(r["pca"] - 66) <= 3


def test_estimator_reports_ok_when_still():
    est = HREstimator()
    s = _synthetic(72)
    est.update(s, now=s[-1]["t"])
    res = est.result(now=s[-1]["t"])
    assert res["status"] == "ok"
    assert abs(res["bpm"] - 72) <= 3


def test_estimator_rejects_motion():
    est = HREstimator()
    s = _synthetic(72, motion_g=0.05)
    est.update(s, now=s[-1]["t"])
    res = est.result(now=s[-1]["t"])
    assert res["bpm"] is None
    assert res["status"] == "hold_still"


def test_estimator_needs_ten_seconds():
    est = HREstimator()
    s = _synthetic(72, seconds=4)
    est.update(s, now=s[-1]["t"])
    assert est.result(now=s[-1]["t"]) ["status"] == "measuring"


def test_value_goes_stale():
    est = HREstimator()
    s = _synthetic(72)
    est.update(s, now=s[-1]["t"])
    assert est.result(now=s[-1]["t"] + 60)["bpm"] is None


def test_beats_have_interval_and_acceleration():
    est = HREstimator()
    s = _synthetic(60, seconds=20)
    # feed like the server: a call every 0.5 s with the samples received so far
    for k in range(int(10.5 * FS), len(s) + 1, int(0.5 * FS)):
        est.update(s[:k], now=s[k - 1]["t"])
    beats = est.result(now=s[-1]["t"])["beats"]
    assert len(beats) >= 7
    ibis = [b["ibi_ms"] for b in beats if "ibi_ms" in b]
    assert ibis and all(abs(i - 1000) <= 100 for i in ibis)
    assert all(b["accel_mg"] >= 0 for b in beats)


def test_beats_arrive_within_about_one_second():
    est = HREstimator()
    s = _synthetic(60, seconds=20)
    lags = []
    for k in range(int(10.5 * FS), len(s) + 1, int(0.5 * FS)):
        now = s[k - 1]["t"]
        n = len(est.beats)
        est.update(s[:k], now=now)
        if n:  # skip the first call, which backfills the opening window
            lags += [now - b["t"] for b in list(est.beats)[n:]]
    assert lags and max(lags) <= 1.2
