"""Thryve wearable data loader (heart rate only). Local data, licence: never copy outside data/.

Falls back to an authored simulated person (source "simulated") when THRYVE_DIR is missing.
"""
import csv
import os
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

DEFAULT_DIR = "data/hackathon_thryve_wearable_data_1k"
MIN_EPOCHS_FULL_DAY = 90  # of 96
ROOT = Path(__file__).resolve().parent.parent


def thryve_dir() -> Path | None:
    p = Path(os.environ.get("THRYVE_DIR", DEFAULT_DIR))
    if not p.is_absolute():
        p = ROOT / p
    return p if (p / "epoch").is_dir() else None


def _simulated() -> dict:
    rng = np.random.default_rng(117)
    end = date(2025, 10, 22)
    epochs: dict[str, list] = {}
    for i in range(70, -1, -1):
        d = end - timedelta(days=i)
        bump, dip = 0.0, 0.14
        if i <= 2:
            bump, dip = 11.0 + rng.normal(0, 1), 0.05
        base = 58 + bump + rng.normal(0, 1.0)
        pts = []
        for k in range(96):
            h = k / 4
            night = 1 - dip if h < 6 else 1.0
            ramp = 1 + 0.12 * np.sin(np.pi * (h - 6) / 14) if 6 <= h <= 20 else 1.0
            v = base * night * (ramp if h >= 6 else 1) + rng.normal(0, 1.2)
            pts.append((datetime(d.year, d.month, d.day) + timedelta(minutes=15 * k), int(round(v))))
        epochs[d.isoformat()] = pts
    return {"source": "simulated", "epochs": epochs, "daily_resting": {}}


@lru_cache(maxsize=8)
def load_person(person: str = "U0117") -> dict | None:
    """Return {"source", "epochs": {day: [(datetime, hr)]}, "daily_resting": {day: hr}} or None."""
    base = thryve_dir()
    if base is None:
        return _simulated()
    ep_file, d_file = base / "epoch" / f"{person}.csv", base / "daily" / f"{person}.csv"
    if not ep_file.exists():
        return None
    epochs: dict[str, list] = {}
    with open(ep_file, newline="") as f:
        for row in csv.DictReader(f):
            if row["data_type_id"] != "3000":
                continue
            t = datetime.fromisoformat(row["start"])
            epochs.setdefault(t.date().isoformat(), []).append((t, int(float(row["value"]))))
    daily: dict[str, int] = {}
    if d_file.exists():
        with open(d_file, newline="") as f:
            for row in csv.DictReader(f):
                if row["data_type_id"] == "3001":
                    daily[row["day"]] = int(float(row["value"]))
    for v in epochs.values():
        v.sort()
    return {"source": "thryve", "epochs": epochs, "daily_resting": daily}


def resting_from_epochs(pts: list) -> int | None:
    """Lowest mean over 4 back-to-back 15-minute epochs (needs contiguous epochs)."""
    best = None
    for i in range(len(pts) - 3):
        w = pts[i:i + 4]
        if (w[3][0] - w[0][0]) != timedelta(minutes=45):
            continue
        m = sum(v for _, v in w) / 4
        best = m if best is None or m < best else best
    return None if best is None else int(round(best))


def resting_hr(data: dict, day: str) -> int | None:
    pts = data["epochs"].get(day, [])
    # A day with big gaps (no night) would give a biased "lowest hour": use the device's daily value then.
    r = resting_from_epochs(pts) if len(pts) >= MIN_EPOCHS_FULL_DAY else None
    if r is None and day in data["daily_resting"]:
        return data["daily_resting"][day]
    return r if r is not None else resting_from_epochs(pts)


def day_night(data: dict, day: str) -> tuple[float | None, float | None]:
    pts = data["epochs"].get(day, [])
    dayv = [v for t, v in pts if 8 <= t.hour < 20]
    nightv = [v for t, v in pts if t.hour < 6]
    if len(dayv) < 24 or len(nightv) < 16:
        return None, None
    return float(np.mean(dayv)), float(np.mean(nightv))
