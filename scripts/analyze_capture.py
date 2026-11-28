#!/usr/bin/env python3
"""Estimate heart rate from an AirPods motion capture CSV (earbridge output).

Usage:
  analyze_capture.py captures/airpods_X.csv [--garmin 68]
  analyze_capture.py --synthetic [--bpm 72] [--fs 25]
"""
import argparse, os, sys, time
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.signal import butter, sosfiltfilt, find_peaks, welch

LO, HI = 0.7, 3.0
WIN, STEP = 15.0, 5.0
COLS = ["ax", "ay", "az", "rx", "ry", "rz"]


def load(path):
    d = np.genfromtxt(path, delimiter=",", names=True)
    t = d["t"] - d["t"][0]
    return t, {c: d[c] for c in COLS + ["qx", "qy", "qz", "qw"]}


def synth(bpm, fs, dur=60, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(0, dur, 1 / fs)
    f = bpm / 60
    # sharp-ish ballistocardiogram-like pulse train plus respiration drift and noise
    beat = np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * 2 * f * t)
    resp = 3 * np.sin(2 * np.pi * 0.25 * t)
    noise = rng.normal(0, 0.6, t.size)
    sig = {c: 0.01 * rng.normal(0, 1, t.size) for c in COLS}
    sig["az"] = 0.01 * (beat + resp + noise)
    return t, sig


def bandpass(x, fs):
    sos = butter(3, [LO, HI], btype="band", fs=fs, output="sos")
    return sosfiltfilt(sos, x - np.mean(x))


def resample(t, sig, fs):
    tu = np.arange(0, t[-1], 1 / fs)
    return tu, {k: np.interp(tu, t, v) for k, v in sig.items()}


def spectral_bpm(x, fs):
    f, p = welch(x, fs=fs, nperseg=min(len(x), int(fs * 12)), nfft=8192)
    m = (f >= LO) & (f <= HI)
    i = np.argmax(p[m])
    peak = p[m][i]
    # peak sharpness: peak power over mean in-band power
    return f[m][i] * 60, peak / np.mean(p[m])


def pick_signal(sig, fs):
    cands = {c: bandpass(sig[c], fs) for c in COLS}
    cands["acc_mag"] = bandpass(np.sqrt(sig["ax"]**2 + sig["ay"]**2 + sig["az"]**2), fs)
    cands["rot_mag"] = bandpass(np.sqrt(sig["rx"]**2 + sig["ry"]**2 + sig["rz"]**2), fs)
    scores = {k: spectral_bpm(v, fs)[1] for k, v in cands.items()}
    best = max(scores, key=scores.get)
    return best, cands[best], scores


def window_bpm(x, fs):
    """BPM per sliding window from median peak interval."""
    out = []
    n, step = int(WIN * fs), int(STEP * fs)
    for s in range(0, len(x) - n + 1, step):
        w = x[s:s + n]
        pk, _ = find_peaks(w, distance=int(fs * 60 / 200), prominence=0.3 * np.std(w))
        if len(pk) >= 4:
            ibi = np.diff(pk) / fs
            out.append((s / fs + WIN / 2, 60 / np.median(ibi)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--garmin", type=float)
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--bpm", type=float, default=72)
    ap.add_argument("--fs", type=float, default=25, help="synthetic sample rate (use the measured Hz)")
    a = ap.parse_args()

    if a.synthetic:
        t, sig = synth(a.bpm, a.fs)
        name, truth = "synthetic", a.bpm
    elif a.csv:
        t, sig = load(a.csv)
        name, truth = os.path.splitext(os.path.basename(a.csv))[0], a.garmin
    else:
        ap.error("give a CSV or --synthetic")

    fs_meas = (len(t) - 1) / (t[-1] - t[0])
    print(f"Samples: {len(t)}  duration: {t[-1]:.1f}s  measured rate: {fs_meas:.2f} Hz")
    if fs_meas < 8:
        print("NOTE: rate too low for reliable heartbeat detection.")
    fs = 25.0 if fs_meas >= 25 else fs_meas
    tu, sg = resample(t, sig, fs)
    best, x, scores = pick_signal(sg, fs)
    sbpm, sharp = spectral_bpm(x, fs)
    wb = window_bpm(x, fs)
    pbpm = float(np.mean([b for _, b in wb])) if wb else float("nan")
    print(f"Best channel: {best} (sharpness {scores[best]:.1f}; others: "
          + ", ".join(f"{k}={v:.1f}" for k, v in scores.items() if k != best) + ")")
    print(f"Spectral BPM: {sbpm:.1f}   Peak-interval mean BPM: {pbpm:.1f}")
    if len(wb) > 1:
        print(f"Window BPMs: {[round(b) for _, b in wb]}  (std {np.std([b for _, b in wb]):.1f})")
    q = "good" if sharp > 4 else "weak" if sharp > 2.5 else "poor (no clear cardiac peak)"
    print(f"Signal quality: {q} (spectral peak ratio {sharp:.1f})")
    est = sbpm
    status = 0
    if truth is not None:
        err = est - truth
        print(f"Reference {truth:.0f} BPM -> error {err:+.1f} BPM")
        ok = abs(err) <= 5 and sharp > 2.5
        print("RESULT:", "GO (within 5 BPM, clear peak)" if ok else "NO-GO (outside 5 BPM or no clear peak)")
        status = 0 if ok else 1
    fig, ax = plt.subplots(3, 1, figsize=(10, 8))
    ax[0].plot(tu, x, lw=0.8); ax[0].set_title(f"{name}: band-passed {best} ({LO}-{HI} Hz)")
    f, p = welch(x, fs=fs, nperseg=min(len(x), int(fs * 12)), nfft=8192)
    ax[1].plot(f * 60, p); ax[1].set_xlim(30, 200); ax[1].set_xlabel("BPM")
    ax[1].axvline(sbpm, color="r", ls="--", label=f"est {sbpm:.0f}")
    if truth is not None: ax[1].axvline(truth, color="g", ls=":", label=f"ref {truth:.0f}")
    ax[1].legend()
    if wb:
        ax[2].plot([w for w, _ in wb], [b for _, b in wb], "o-")
        if truth is not None: ax[2].axhline(truth, color="g", ls=":")
    ax[2].set_ylabel("BPM / window"); ax[2].set_xlabel("s")
    plt.tight_layout()
    os.makedirs("captures", exist_ok=True)
    out = f"captures/{name}_analysis.png"
    plt.savefig(out, dpi=110); print("Plot:", out)
    if a.synthetic:
        ok = abs(sbpm - truth) < 2 and abs(pbpm - truth) < 3
        print("SYNTHETIC", "PASS" if ok else "FAIL")
        sys.exit(0 if ok else 1)
    sys.exit(status)


if __name__ == "__main__":
    main()
