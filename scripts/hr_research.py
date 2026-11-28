"""Heart-rate-from-AirPods-IMU research: compare simple estimators on captures.

Usage: .venv/bin/python scripts/hr_research.py [capture.csv ...]
Default: the three captures in captures/. numpy/scipy only.
Reference HR (Garmin Venu 2) for the clean capture: 63-67 BPM, so target=65.
"""
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt, hilbert, welch, detrend

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ["airpods_20261128_131848.csv", "airpods_20261128_133230.csv",
           "airpods_20261128_131238.csv",
           "airpods_20261128_131505.csv"]
CH = ["ax", "ay", "az", "rx", "ry", "rz"]
FS = 50.0
TARGET, TOL = 65.0, 5.0
LO_BPM, HI_BPM = 42.0, 180.0  # search range 0.7-3 Hz


def load(path):
    d = np.genfromtxt(path, delimiter=",", names=True)
    t = d["t"] - d["t"][0]
    # resample to a uniform 50 Hz grid (captures can have jitter / gaps)
    tu = np.arange(0, t[-1], 1 / FS)
    X = np.stack([np.interp(tu, t, d[c]) for c in CH], axis=1)
    return X


def bp(x, lo, hi, order=4):
    sos = butter(order, [lo, hi], btype="band", fs=FS, output="sos")
    return sosfiltfilt(sos, x, axis=0)


def zs(x):
    return (x - x.mean(0)) / (x.std(0) + 1e-12)


# ---------- fusion ----------
def fuse_norm(X):
    return np.sqrt((zs(X) ** 2).sum(1))


def fuse_pca(X):
    Z = zs(X)
    u, s, vt = np.linalg.svd(Z, full_matrices=False)
    return Z @ vt[0]


def fuse_best_axis(X):
    # axis with the most energy in the 5-25 Hz band relative to total
    Z = bp(zs(X), 5, 24)
    return Z[:, np.argmax(Z.std(0))]


# ---------- estimators (each takes a window of shape (n,6), returns BPM) ----------
def autocorr_bpm(env):
    env = detrend(env)
    env = env - env.mean()
    n = len(env)
    ac = np.correlate(env, env, "full")[n - 1:]
    ac /= ac[0] + 1e-12
    lmin, lmax = int(FS * 60 / HI_BPM), int(FS * 60 / LO_BPM)
    seg = ac[lmin:lmax + 1]
    # prefer first strong local max; fall back to global max
    pk = [i for i in range(1, len(seg) - 1) if seg[i] > seg[i - 1] and seg[i] >= seg[i + 1]]
    if not pk:
        return np.nan
    best = max(pk, key=lambda i: seg[i])
    return 60.0 * FS / (best + lmin)


def env_signal(x, lo=5, hi=24):
    """Band-pass, Hilbert envelope, low-pass to the cardiac range."""
    b = bp(x, lo, hi)
    e = np.abs(hilbert(b, axis=0))
    return bp(e, 0.7, 3.0, 2)


def est_a(W):  # (a) 5-25 Hz bp -> Hilbert envelope -> autocorr, per-channel fused by norm
    e = env_signal(zs(W))
    return autocorr_bpm(np.sqrt((zs(e) ** 2).sum(1)))


def est_a_best(W):  # (a) on the single strongest channel
    e = env_signal(zs(W))
    return autocorr_bpm(e[:, np.argmax(bp(zs(W), 5, 24).std(0))])


def est_a_ry(W):  # (a) fixed gyro-y channel (chosen after seeing the two clean captures)
    return autocorr_bpm(env_signal(zs(W))[:, CH.index("ry")])


def est_b_norm(W):  # (b) norm fusion, then (a)
    e = env_signal(fuse_norm(bp(zs(W), 5, 24))[:, None] * 1.0)
    return autocorr_bpm(e[:, 0])


def est_b_pca(W):  # (b) PCA fusion then band-pass+envelope+autocorr
    x = fuse_pca(W)[:, None]
    return autocorr_bpm(env_signal(x)[:, 0])


def harmonic_bpm(sig, nh=3):
    f, p = welch(detrend(sig, axis=0), fs=FS, nperseg=min(len(sig), 512), noverlap=None)
    cand = np.arange(LO_BPM, HI_BPM, 0.5) / 60.0
    sc = []
    for f0 in cand:
        s = 0.0
        for h in range(1, nh + 1):
            s += np.interp(f0 * h, f, p) / h
        sc.append(s)
    return 60.0 * cand[int(np.argmax(sc))]


def est_c_raw(W):  # (c) harmonic sum on PCA-fused raw signal 0.7-12 Hz
    x = bp(fuse_pca(W)[:, None], 0.7, 12)[:, 0]
    return harmonic_bpm(x)


def est_c_env(W):  # (c) harmonic sum on the 5-25 Hz envelope of the PCA signal
    x = env_signal(fuse_pca(W)[:, None])[:, 0]
    return harmonic_bpm(x)


def est_c_perch(W):  # (c) per-channel harmonic spectra summed (no fusion first)
    Z = bp(zs(W), 0.7, 12)
    f, p = welch(detrend(Z, axis=0), fs=FS, nperseg=min(len(Z), 512), axis=0)
    p = (p / p.sum(0)).sum(1)
    cand = np.arange(LO_BPM, HI_BPM, 0.5) / 60.0
    sc = [sum(np.interp(f0 * h, f, p) / h for h in range(1, 4)) for f0 in cand]
    return 60.0 * cand[int(np.argmax(sc))]


def est_d_paper(W):
    """(d) Approximation of EarCardio's classical front end ONLY: keep >3.25 Hz
    (their SWT level J=2 at 25 Hz drops motion below fs/2^(J+1)=3.25 Hz),
    fuse the 6 axes, take the envelope, autocorrelate. Their neural SCG
    reconstruction (trained on 100 subjects) is NOT reproduced here."""
    x = bp(zs(W), 3.25, 24)
    x = fuse_pca(x)[:, None]
    e = bp(np.abs(hilbert(x, axis=0)), 0.7, 3.0, 2)[:, 0]
    return autocorr_bpm(e)


METHODS = [
    ("a  env+acorr (norm of 6 envs)", est_a),
    ("a  env+acorr (best channel)", est_a_best),
    ("a  env+acorr (fixed ry channel)", est_a_ry),
    ("b  norm fusion -> env+acorr", est_b_norm),
    ("b  PCA fusion -> env+acorr", est_b_pca),
    ("c  harmonic sum, PCA raw", est_c_raw),
    ("c  harmonic sum, PCA env", est_c_env),
    ("c  harmonic sum, per-ch spectra", est_c_perch),
    ("d  paper front end (>3.25Hz)", est_d_paper),
]


def windows(X, win_s, hop_s):
    n, h = int(win_s * FS), int(hop_s * FS)
    return [X[i:i + n] for i in range(0, len(X) - n + 1, h)]


def run(path):
    X = load(path)
    print(f"\n=== {Path(path).name}  ({len(X) / FS:.1f} s @ {FS:.0f} Hz) ===")
    out = {}
    for win_s, hop_s in [(10, 5), (20, 10)]:
        Ws = windows(X, win_s, hop_s)
        print(f"-- window {win_s}s, hop {hop_s}s, {len(Ws)} windows; target {TARGET:.0f}+-{TOL:.0f} BPM")
        print(f"{'method':34s} {'within5':>8s}  per-window BPM")
        for name, fn in METHODS:
            b = np.array([fn(W) for W in Ws], dtype=float)
            ok = np.abs(b - TARGET) <= TOL
            share = float(np.mean(ok)) if len(b) else 0.0
            out[(win_s, name)] = share
            print(f"{name:34s} {share * 100:7.0f}%  " + " ".join(f"{v:5.0f}" for v in b))
    return out


def main():
    paths = sys.argv[1:] or [str(ROOT / "captures" / n) for n in DEFAULT]
    res = {}
    for p in paths:
        res[Path(p).name] = run(p)
    print("\n=== summary: share of windows within 5 BPM of 65, per capture (10s / 20s) ===")
    names = list(res)
    print(f"{'method':34s} " + " ".join(f"{n[-10:-4]:>10s}" for n in names))
    for m, _ in METHODS:
        print(f"{m:34s} " + " ".join(
            f"{res[n][(10, m)] * 100:4.0f}/{res[n][(20, m)] * 100:<4.0f} " for n in names))
    clean = [n for n in names if n.endswith(("131848.csv", "133230.csv"))]
    go = [m for m, _ in METHODS if all(res[n][(w, m)] >= 0.8 for n in clean for w in (10, 20))]
    print("\nMethods >=80% on BOTH clean captures, both window lengths:", go or "none")
    print("VERDICT:", "GO (clean seated only)" if go else "NO-GO",
          "(threshold 80%; tuned on these two captures, no held-out data)")


if __name__ == "__main__":
    main()
