"""Motion-tolerant heart-rate experiments on the 3-minute moving capture.

Reference (Garmin Venu 2, read by the user): still ~62, talking ~73, walking ~82 BPM.
Phases from the measured head motion: still 0-45 s, talking 45-100 s, walking 100-175 s.
Usage: python scripts/motion_hr.py [capture.csv]
"""
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, detrend, hilbert, sosfiltfilt, welch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.hr_estimator import _autocorr_bpm, _envelope, _zs  # noqa: E402

FS = 50.0
CH = ("ax", "ay", "az", "rx", "ry", "rz")
PATH = sys.argv[1] if len(sys.argv) > 1 else "captures/airpods_20261128_140646.csv"
HI = butter(4, [5, 24], btype="band", fs=FS, output="sos")
LO = butter(2, [0.5, 4.0], btype="band", fs=FS, output="sos")
ENV = butter(2, [0.7, 3.0], btype="band", fs=FS, output="sos")


def ref_at(t):
    return 62 if t < 45 else 73 if t < 100 else 82


def phase(t):
    return "still" if t < 45 else "talk" if t < 100 else "walk"


def load(path):
    d = np.genfromtxt(path, delimiter=",", names=True)
    t = d["t"] - d["t"][0]
    tu = np.arange(0, t[-1], 1 / FS)
    return tu, np.stack([np.interp(tu, t, d[c]) for c in CH], axis=1)


def masked_autocorr_bpm(env, mask, lo_bpm=45, hi_bpm=150, exclude=None):
    """Autocorrelation using only samples where mask is True (normalised per lag)."""
    x = np.where(mask, env - env[mask].mean() if mask.any() else env, 0.0)
    m = mask.astype(float)
    n = len(x)
    num = np.correlate(x, x, "full")[n - 1:]
    cnt = np.correlate(m, m, "full")[n - 1:]
    ac = np.where(cnt > 0.25 * n, num / np.maximum(cnt, 1), 0.0)
    ac /= ac[0] + 1e-12
    lmin, lmax = int(FS * 60 / hi_bpm), int(FS * 60 / lo_bpm)
    best, bv = None, -1.0
    for L in range(lmin + 1, lmax):
        if ac[L] > ac[L - 1] and ac[L] >= ac[L + 1]:
            b = 60 * FS / L
            if exclude and any(abs(b - e) / e < 0.08 for e in exclude):
                continue
            if ac[L] > bv:
                best, bv = b, ac[L]
    return best if best else np.nan


def cadence_bpm(W):
    """Dominant 1-3 Hz head-motion rhythm (steps, nodding) in events per minute."""
    a = sosfiltfilt(LO, np.sqrt((W[:, :3] ** 2).sum(1)))
    f, p = welch(a, FS, nperseg=len(a))
    m = (f > 0.8) & (f < 3.0)
    return 60 * f[m][np.argmax(p[m])]


def motion_mask(W, k=1.5):
    """True where the low-frequency head motion is small (gaps between nods/steps)."""
    lf = np.sqrt((sosfiltfilt(LO, W, axis=0) ** 2).sum(1))
    sm = np.convolve(lf, np.ones(10) / 10, "same")
    return sm < k * np.median(sm)


def regress_out(W):
    """Remove from ry (5-24 Hz) what is linearly explained by the other channels' motion."""
    B = sosfiltfilt(HI, _zs(W), axis=0)
    y = B[:, CH.index("ry")]
    A = np.delete(B, CH.index("ry"), axis=1)
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    return y - A @ coef


def env_of(x):
    return sosfiltfilt(ENV, np.abs(hilbert(x)))


METHODS = {
    "baseline ry": lambda W: _autocorr_bpm(_envelope(_zs(W)[:, CH.index("ry")])),
    "gap mask": lambda W: masked_autocorr_bpm(_envelope(_zs(W)[:, CH.index("ry")]), motion_mask(W)),
    "cadence excl": lambda W: masked_autocorr_bpm(_envelope(_zs(W)[:, CH.index("ry")]),
                                                  np.ones(len(W), bool),
                                                  exclude=[cadence_bpm(W) * k for k in (0.5, 1, 2)]),
    "regress": lambda W: _autocorr_bpm(env_of(regress_out(W))),
    "regress+gap+cad": lambda W: masked_autocorr_bpm(env_of(regress_out(W)), motion_mask(W),
                                                     exclude=[cadence_bpm(W) * k for k in (0.5, 1, 2)]),
}


def main():
    tu, X = load(PATH)
    n, h = int(10 * FS), int(5 * FS)
    res = {m: {"still": [], "talk": [], "walk": []} for m in METHODS}
    print(f"{'t':>4} {'ref':>4} {'cad':>4} " + " ".join(f"{m[:13]:>14}" for m in METHODS))
    for s in range(int(5 * FS), len(X) - n + 1, h):  # skip the first 5 s (setup motion)
        W = X[s:s + n]
        mid = tu[s + n // 2]
        ref = ref_at(mid)
        row = []
        for m, f in METHODS.items():
            b = f(W)
            row.append(b)
            res[m][phase(mid)].append(abs(b - ref) <= 7 if np.isfinite(b) else False)
        print(f"{mid:4.0f} {ref:4d} {cadence_bpm(W):4.0f} " + " ".join(f"{b:14.0f}" for b in row))
    print("\nshare of windows within 7 BPM of the Garmin (user-read, approximate):")
    print(f"{'method':18s} {'still':>6} {'talk':>6} {'walk':>6}")
    for m in METHODS:
        print(f"{m:18s} " + " ".join(f"{100 * np.mean(res[m][p]):5.0f}%" for p in ("still", "talk", "walk")))


if __name__ == "__main__":
    main()
