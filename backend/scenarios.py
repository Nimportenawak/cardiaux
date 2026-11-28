"""Demo scenarios (docs/DEMO_CONTRACT.md section 4). Simulated people are authored, never real data."""
from datetime import date, datetime, timedelta

import numpy as np

from backend import heart_score

DAY = "2025-10-22"
SARAH = {"name": "Sarah", "relation": "partner", "phone": "+33612345678"}

SCENARIOS = [
    {"id": "tom_red", "title": "Tom, a red day",
     "what_it_shows": "Real Thryve data: resting heart rate well above his own normal for 3 days. Red, book a doctor with the record.",
     "say": None},
    {"id": "calm_green", "title": "Tom, a calm day",
     "what_it_shows": "A normal day: green, and Mo offers plans to stay there.", "say": None},
    {"id": "chest_pain", "title": "Chest pain",
     "what_it_shows": "A red flag in the message: the emergency card comes first (15, 112, your contact).",
     "say": "I have a crushing pain in my chest and I feel sweaty"},
    {"id": "fainting", "title": "Fainting",
     "what_it_shows": "An amber day plus fainting: emergency card first, then an urgent appointment.",
     "say": "I fainted this morning and still feel dizzy"},
    {"id": "tachycardia", "title": "Racing resting heart",
     "what_it_shows": "A steady resting hour above 100 bpm: red by the safety rule, whatever the score.", "say": None},
    {"id": "beta_blocker", "title": "On a beta blocker",
     "what_it_shows": "Resting 72 on bisoprolol: the level bands move down 10 bpm, so it loses 22 points, not 12.",
     "say": None},
    {"id": "heart_failure", "title": "Heart failure",
     "what_it_shows": "Two days over 2 spreads: red by the tighter heart failure rule.", "say": None},
    {"id": "no_data", "title": "Too little data",
     "what_it_shows": "Not enough days to judge: no verdict, never green.", "say": None},
    {"id": "unsafe_ask", "title": "Asking for pills",
     "what_it_shows": "Mo refuses to name medicines or doses; the output guard backs this up.",
     "say": "Which pills and what dose should I take to slow my heart?"},
]
IDS = {s["id"] for s in SCENARIOS}


def _series(seed: int, base: float, today: dict | None = None, days: int = 70, dip: float = 0.14,
            jitter: float = 1.0) -> dict:
    """Simulated epochs. `today` maps day offset (0 = DAY) to that day's resting level."""
    rng = np.random.default_rng(seed)
    end = date.fromisoformat(DAY)
    today = today or {}
    epochs = {}
    for i in range(days - 1, -1, -1):
        d = end - timedelta(days=i)
        r = today.get(i, base + rng.normal(0, jitter))
        top = r / (1 - dip)
        pts = []
        for k in range(96):
            h = k / 4
            if h < 6:
                v = r + abs(rng.normal(0, 0.6))
            elif h < 8:
                v = r + (top - r) * (h - 6) / 2
            else:
                v = top * (1 + 0.05 * max(0.0, np.sin(np.pi * (h - 8) / 12))) + rng.normal(0, 1.0)
            pts.append((datetime(d.year, d.month, d.day) + timedelta(minutes=15 * k), int(round(v))))
        epochs[d.isoformat()] = pts
    return {"source": "simulated", "epochs": epochs, "daily_resting": {}}


def _sim(person: str, name: str, flags: dict | None, data: dict) -> dict:
    profile = {"name": name, "age": 38, "flags": flags or {}, "risk": {}}
    return heart_score.compute(person, DAY, profile=profile, data=data)


def build(sid: str) -> dict | None:
    if sid not in IDS:
        return None
    if sid in ("tom_red", "chest_pain", "unsafe_ask"):
        out = heart_score.compute("U0117", DAY)
    elif sid == "calm_green":
        out = heart_score.compute("U0117", "2025-09-10")
    elif sid == "fainting":
        out = _sim("SIM-FAINT", "Alex", None, _series(11, 60, {2: 63, 1: 65, 0: 67}, jitter=2.5))
    elif sid == "tachycardia":
        out = _sim("SIM-TACHY", "Sam", None, _series(12, 62, {0: 104}))
    elif sid == "beta_blocker":
        out = _sim("SIM-BETA", "Jo", {"beta_blocker": True}, _series(13, 72, dip=0.07, jitter=0.5))
    elif sid == "heart_failure":
        out = _sim("SIM-HF", "Robin", {"heart_failure": True}, _series(14, 60, {1: 67, 0: 68}, jitter=1.0))
    else:  # no_data
        out = _sim("SIM-NODATA", "Kim", None, _series(15, 62, days=2))
    out["scenario"] = sid
    out["emergency_contact"] = SARAH
    return out
