"""Heart rate from AirPods motion (experimental, wellness only, not a medical device).

Method (validated offline on 4 seated captures vs a Garmin Venu 2, see docs/HR_RESEARCH.md):
gyro-y channel, band-pass 5-24 Hz (heartbeat vibration), Hilbert envelope, band-pass
0.7-3 Hz, autocorrelation peak over a 10 s window. A second estimate (PCA fusion of the
six channels) must agree, the head must be still, and the result is the median of the
last accepted windows. Otherwise no number is shown.
"""
from collections import deque
from typing import Optional

import numpy as np
from scipy.signal import butter, detrend, hilbert, sosfiltfilt

FS = 50.0
WINDOW_S = 10.0
CHANNELS = ("ax", "ay", "az", "rx", "ry", "rz")
LO_BPM, HI_BPM = 45.0, 150.0
STILL_STD_G = 0.006        # std of |userAcceleration| over the window
AGREE_BPM = 8.0            # ry vs PCA estimate must agree within this
SMOOTH_N = 3               # median over the last accepted windows
STALE_S = 20.0
BPM_EVERY_S = 1.0          # recompute the BPM number this often
BEAT_WINDOW_S = 5.0        # window for low-latency beat detection             # drop the shown value if nothing accepted for this long

_SOS_HI = butter(4, [5, 24], btype="band", fs=FS, output="sos")
_SOS_ENV = butter(2, [0.7, 3.0], btype="band", fs=FS, output="sos")
_SOS_TIMING = butter(2, 6.0, btype="low", fs=FS, output="sos")  # sharper envelope for beat timing


def _zs(x: np.ndarray) -> np.ndarray:
    return (x - x.mean(0)) / (x.std(0) + 1e-12)


def _envelope(x: np.ndarray) -> np.ndarray:
    return sosfiltfilt(_SOS_ENV, np.abs(hilbert(sosfiltfilt(_SOS_HI, x, axis=0), axis=0)), axis=0)


def _autocorr_bpm(env: np.ndarray) -> float:
    env = detrend(env)
    env = env - env.mean()
    n = len(env)
    ac = np.correlate(env, env, "full")[n - 1:]
    ac /= ac[0] + 1e-12
    lmin, lmax = int(FS * 60 / HI_BPM), int(FS * 60 / LO_BPM)
    seg = ac[lmin:lmax + 1]
    peaks = [i for i in range(1, len(seg) - 1) if seg[i] > seg[i - 1] and seg[i] >= seg[i + 1]]
    if not peaks:
        return float("nan")
    best = max(peaks, key=lambda i: seg[i])
    return 60.0 * FS / (best + lmin)


def estimate_window(X: np.ndarray) -> dict:
    """X: (n, 6) uniform 50 Hz window in CHANNELS order. Returns raw estimates and stillness."""
    acc_std = float(np.sqrt((X[:, :3] ** 2).sum(1)).std())
    Z = _zs(X)
    ry = _autocorr_bpm(_envelope(Z[:, CHANNELS.index("ry")]))
    _, _, vt = np.linalg.svd(Z, full_matrices=False)
    pca = _autocorr_bpm(_envelope(Z @ vt[0]))
    return {"ry": ry, "pca": pca, "acc_std": acc_std}


def vibration_wave(X: np.ndarray, t0: float) -> dict:
    """Heartbeat vibration envelope (gyro-y, 5-24 Hz) at 25 Hz, scaled 0-1, for display."""
    ry = _zs(X)[:, CHANNELS.index("ry")]
    env = sosfiltfilt(_SOS_TIMING, np.abs(hilbert(sosfiltfilt(_SOS_HI, ry))))[::2]
    lo, hi = float(np.percentile(env, 5)), float(np.percentile(env, 99))
    v = np.clip((env - lo) / (hi - lo + 1e-12), 0, 1)
    return {"t0": round(float(t0), 3), "fs": FS / 2, "v": [round(float(x), 3) for x in v]}


def detect_beats(X: np.ndarray, t0: float, bpm: float) -> list:
    """Individual heartbeats in a still window (X uniform 50 Hz from time t0).

    Beat timing comes from the gyro-y heartbeat envelope; for each beat the peak of the
    5-24 Hz band-passed acceleration magnitude within +/-150 ms is reported in milli-g.
    """
    if not (LO_BPM <= bpm <= HI_BPM):
        return []
    ry = _zs(X)[:, CHANNELS.index("ry")]
    env = sosfiltfilt(_SOS_TIMING, np.abs(hilbert(sosfiltfilt(_SOS_HI, ry))))
    period = FS * 60.0 / bpm
    # rate-guided tracking: first beat = strongest envelope point in the first period,
    # each next beat = strongest point 0.75-1.25 periods later; weak points are skipped.
    floor = float(np.median(env))
    idx, i = [], int(np.argmax(env[: int(period) + 1]))
    while i < len(env):
        if env[i] > floor:
            idx.append(i)
        lo, hi = i + int(0.75 * period), min(len(env), i + int(1.25 * period) + 1)
        if lo >= len(env):
            break
        i = lo + int(np.argmax(env[lo:hi]))
    edge = int(0.3 * period)  # filter edge effects distort beats at the window boundaries
    idx = [i for i in idx if edge <= i < len(env) - edge]
    acc = np.sqrt((sosfiltfilt(_SOS_HI, X[:, :3], axis=0) ** 2).sum(1))
    half = int(0.15 * FS)
    beats = []
    for i in idx:
        lo, hi = max(0, i - half), min(len(acc), i + half + 1)
        j = lo + int(np.argmax(acc[lo:hi]))
        beats.append({"t": round(float(t0 + i / FS), 3), "accel_mg": round(float(acc[j]) * 1000, 2)})
    for a, b in zip(beats, beats[1:]):
        gap = b["t"] - a["t"]
        if gap <= 1.3 * 60.0 / bpm:          # no interval across a skipped (weak) beat
            b["ibi_ms"] = int(round(gap * 1000))
    return beats


def resample(samples: list, end_t: float, window_s: float = WINDOW_S) -> Optional[np.ndarray]:
    """Uniform 50 Hz grid over [end_t - window_s, end_t] from raw samples, or None if too sparse."""
    win = [s for s in samples if s["t"] >= end_t - window_s - 0.1]
    if len(win) < 0.8 * window_s * FS:
        return None
    t = np.array([s["t"] for s in win])
    if t[-1] - t[0] < 0.9 * window_s or np.max(np.diff(t)) > 0.5:
        return None
    tu = np.arange(end_t - window_s, end_t, 1 / FS)
    return np.stack([np.interp(tu, t, [s[c] for s in win]) for c in CHANNELS], axis=1)


class HREstimator:
    def __init__(self) -> None:
        self.accepted: deque = deque(maxlen=SMOOTH_N)
        self.last_status = "no_data"
        self.last_raw: Optional[dict] = None
        self.beats: deque = deque(maxlen=30)
        self.wave: Optional[dict] = None
        self._bpm_t = -1e9

    def update(self, samples: list, now: float) -> None:
        """Call often (every 0.5 s). BPM is recomputed every BPM_EVERY_S on a 10 s window;
        beats are found every call on the last BEAT_WINDOW_S, so they appear within ~1 s."""
        if not samples:
            self.last_status = "no_data"
            return
        end = samples[-1]["t"]
        if now - self._bpm_t >= BPM_EVERY_S:
            self._bpm_t = now
            self._update_bpm(samples, end, now)
        self._update_beats(samples, end, now)

    def _update_bpm(self, samples: list, end: float, now: float) -> None:
        X = resample(samples, end)
        if X is None:
            self.last_status = "measuring"
            return
        r = estimate_window(X)
        self.last_raw = r
        self.wave = vibration_wave(X, end - WINDOW_S)
        if r["acc_std"] > STILL_STD_G:
            self.last_status = "hold_still"
            return
        ry, pca = r["ry"], r["pca"]
        if np.isnan(ry) or np.isnan(pca) or abs(ry - pca) > AGREE_BPM:
            self.last_status = "low_quality"
            return
        self.accepted.append((now, ry))
        self.last_status = "ok"

    def _update_beats(self, samples: list, end: float, now: float) -> None:
        fresh = [b for t, b in self.accepted if now - t <= STALE_S]
        if not fresh or self.last_status not in ("ok", "ok_holding"):
            return
        X = resample(samples, end, BEAT_WINDOW_S)
        if X is None or float(np.sqrt((X[:, :3] ** 2).sum(1)).std()) > STILL_STD_G:
            return
        bpm = float(np.median(fresh))
        last_t = self.beats[-1]["t"] if self.beats else -1.0
        min_gap = 0.6 * 60.0 / bpm  # windows overlap: keep only beats clearly after the last one
        new = [b for b in detect_beats(X, end - BEAT_WINDOW_S, bpm) if b["t"] > last_t + min_gap]
        if new and self.beats:
            gap = new[0]["t"] - last_t
            new[0].pop("ibi_ms", None)
            if gap <= 1.3 * 60.0 / bpm:
                new[0]["ibi_ms"] = int(round(gap * 1000))
        self.beats.extend(new)

    def result(self, now: float) -> dict:
        fresh = [b for t, b in self.accepted if now - t <= STALE_S]
        if not fresh:
            bpm, status = None, self.last_status
        else:
            bpm = int(round(float(np.median(fresh))))
            # "ok_holding": showing the recent value while the current window is rejected
            status = "ok" if self.last_status == "ok" else "ok_holding"
        beats = [b for b in self.beats if now - b["t"] <= STALE_S][-15:]
        return {"bpm": bpm, "status": status, "windows": len(fresh),
                "method": "airpods-motion-experimental", "beats": beats,
                "wave": self.wave if self.wave and now - self.wave["t0"] <= STALE_S else None}
