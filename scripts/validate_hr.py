"""Validate AirPods heart-rate estimation against a Garmin activity export.

Usage:
  python scripts/validate_hr.py captures/airpods_X.csv --tcx garmin.tcx [--win 10] [--method ry]
  python scripts/validate_hr.py captures/airpods_X.csv --ref 65        (constant reference)

Prints per-window AirPods BPM vs Garmin BPM, mean absolute error and the share
of windows within 5 BPM. Methods are imported from scripts/hr_research.py.
"""
import argparse
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import hr_research as R  # noqa: E402

METHODS = {
    "ry": R.est_a_ry,
    "best": R.est_a_best,
    "pca": R.est_b_pca,
    "harm_env": R.est_c_env,
}


def load_capture(path):
    d = np.genfromtxt(path, delimiter=",", names=True)
    t = d["t"]
    tu = np.arange(t[0], t[-1], 1 / R.FS)
    X = np.stack([np.interp(tu, t, d[c]) for c in R.CH], axis=1)
    return tu, X


def load_tcx(path):
    ns = {"t": "http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2"}
    root = ET.parse(path).getroot()
    ts, hr = [], []
    for tp in root.iter("{%s}Trackpoint" % ns["t"]):
        tm = tp.find("t:Time", ns)
        v = tp.find("t:HeartRateBpm/t:Value", ns)
        if tm is None or v is None:
            continue
        ts.append(datetime.fromisoformat(tm.text.replace("Z", "+00:00")).timestamp())
        hr.append(float(v.text))
    if not ts:
        sys.exit("No heart-rate trackpoints found in the TCX file.")
    return np.array(ts), np.array(hr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--tcx")
    ap.add_argument("--ref", type=float)
    ap.add_argument("--win", type=float, default=10)
    ap.add_argument("--hop", type=float, default=5)
    ap.add_argument("--method", default="all", choices=["all", *METHODS])
    a = ap.parse_args()
    if not a.tcx and a.ref is None:
        sys.exit("Give --tcx <file> or --ref <bpm>.")

    tu, X = load_capture(a.csv)
    if a.tcx:
        rt, rh = load_tcx(a.tcx)
        overlap = (max(tu[0], rt[0]), min(tu[-1], rt[-1]))
        if overlap[1] - overlap[0] < a.win:
            sys.exit(f"Capture and Garmin times do not overlap (capture {tu[0]:.0f}-{tu[-1]:.0f}, "
                     f"garmin {rt[0]:.0f}-{rt[-1]:.0f} Unix s). Check the clock/timezone.")

    n, h = int(a.win * R.FS), int(a.hop * R.FS)
    names = list(METHODS) if a.method == "all" else [a.method]
    rows = []
    for s in range(0, len(X) - n + 1, h):
        W = X[s:s + n]
        mid = tu[s + n // 2]
        ref = a.ref if a.ref is not None else float(np.interp(mid, rt, rh))
        rows.append((mid - tu[0], ref, {m: METHODS[m](W) for m in names}))

    print(f"{'t(s)':>6} {'garmin':>7} " + " ".join(f"{m:>9}" for m in names))
    for t, ref, est in rows:
        print(f"{t:6.0f} {ref:7.0f} " + " ".join(f"{est[m]:9.0f}" for m in names))
    print()
    for m in names:
        e = np.array([r[2][m] for r in rows])
        ref = np.array([r[1] for r in rows])
        ok = ~np.isnan(e)
        err = np.abs(e[ok] - ref[ok])
        print(f"{m:9s} MAE {err.mean():5.1f} BPM   within 5 BPM: {100 * (err <= 5).mean():3.0f}%   "
              f"(n={ok.sum()}, ref range {ref.min():.0f}-{ref.max():.0f})")


if __name__ == "__main__":
    main()
