"""Replay a capture CSV through the live estimator exactly as the server would (every 2 s).

Usage: python scripts/replay_capture_live.py captures/airpods_X.csv [--ref 65]
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.hr_estimator import HREstimator  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--ref", type=float)
    a = ap.parse_args()
    d = np.genfromtxt(a.csv, delimiter=",", names=True)
    cols = ("t", "ax", "ay", "az", "rx", "ry", "rz")
    samples = [dict(zip(cols, (float(r[c]) for c in cols))) for r in d]
    est, shown, statuses = HREstimator(), [], {}
    i, t_end = 0, samples[0]["t"] + 2
    while t_end <= samples[-1]["t"]:
        while i < len(samples) and samples[i]["t"] <= t_end:
            i += 1
        buf = [s for s in samples[:i] if s["t"] >= t_end - 60]
        est.update(buf, t_end)
        r = est.result(t_end)
        statuses[r["status"]] = statuses.get(r["status"], 0) + 1
        if r["bpm"] is not None:
            shown.append(r["bpm"])
        t_end += 2
    total = sum(statuses.values())
    print(f"updates: {total}  status counts: {statuses}")
    if shown:
        v = np.array(shown)
        print(f"shown BPM: n={len(v)}  min {v.min()}  median {np.median(v):.0f}  max {v.max()}")
        if a.ref:
            print(f"within 5 BPM of {a.ref:.0f}: {100 * (np.abs(v - a.ref) <= 5).mean():.0f}%")


if __name__ == "__main__":
    main()
