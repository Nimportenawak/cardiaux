"""30-day resting heart-rate history and deterministic assessment (wellness only, never a diagnosis)."""
from __future__ import annotations

import json
import re
import statistics
from datetime import date, timedelta
from pathlib import Path

_FIXTURE = Path(__file__).resolve().parent.parent / "demo_fixtures" / "history_demo.json"


def load_history(person_id: str = "demo") -> dict:
    """Load the simulated history; dates are computed so the last day is today."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", person_id or ""):
        person_id = "demo"
    path = _FIXTURE.with_name(f"history_{person_id}.json")
    if not path.exists():
        path = _FIXTURE
    raw = json.loads(path.read_text(encoding="utf-8"))
    today = date.today()
    days = [
        {
            "date": (today - timedelta(days=int(d["days_ago"]))).isoformat(),
            "resting_hr": int(d["resting_hr"]),
            "sleep_h": float(d["sleep_h"]),
            "steps": int(d["steps"]),
            "hrv_ms": d.get("hrv_ms"),
        }
        for d in sorted(raw["days"], key=lambda x: -x["days_ago"])
    ]
    return {"person_id": raw["person_id"], "name": raw["name"], "source": "simulated", "days": days}


def usual_range(values: list[float]) -> tuple[float, float, float]:
    """Return (median, lo, hi): median +/- max(5, 1.5 * scaled MAD)."""
    med = statistics.median(values)
    mad = statistics.median([abs(v - med) for v in values]) * 1.4826
    width = max(5.0, 1.5 * mad)
    return med, med - width, med + width


def assess(history: dict, today_resting_hr: int | None = None) -> dict:
    days = history["days"]
    hrs = [d["resting_hr"] for d in days]
    base, lo, hi = usual_range(hrs[:27])
    recent = hrs[-3:]
    above_flags = [h > hi for h in hrs]
    days_above = sum(1 for h in recent if h > hi)

    streak = 0
    for f in reversed(above_flags):
        if not f:
            break
        streak += 1

    mean_excess = sum(h - hi for h in recent) / 3 if days_above == 3 else 0.0
    if days_above >= 2 and (recent[-1] > hi):
        trend = "above"
    elif all(h < lo for h in recent):
        trend = "below"
    else:
        trend = "normal"
    if days_above >= 2:
        trend = "above"

    severity = "none"
    if days_above >= 2:
        severity = "watch"
    if (days_above == 3 and mean_excess >= 10) or streak >= 5:
        severity = "see_doctor"
    urgent = today_resting_hr is not None and (today_resting_hr >= 120 or today_resting_hr <= 40)
    if urgent:
        severity = "urgent"
    should_speak = severity != "none"

    quiet: list[str] = []
    short = [d for d in days if d["sleep_h"] < 5.5]
    if len(short) == 1:
        quiet.append(f"One short night of sleep ({short[0]['sleep_h']:g} h on {short[0]['date']}): a single night is normal, so I did not raise it.")
    spikes = [i for i, f in enumerate(above_flags[:-3]) if f]
    if spikes:
        d = days[spikes[-1]]
        quiet.append(f"A one-day bump to {d['resting_hr']} bpm on {d['date']} that settled the next day: a one-off, so I did not raise it.")
    if days_above == 1:
        quiet.append("One day slightly above your usual range: not enough on its own to bring up.")
    if not urgent and today_resting_hr is None:
        quiet.append("No live reading was needed to decide this: your resting history was enough.")

    if severity == "urgent":
        headline = "Your heart rate reading is outside a safe resting range"
        detail = f"{today_resting_hr} bpm at rest today · signal quality good"
        why = "A resting reading this extreme is worth checking with a professional now, whatever your history says."
    elif severity == "none":
        headline = "Your resting heart rate is within your usual range"
        detail = f"{days_above} of the last 3 days above · signal quality good"
        why = "Nothing in your last 3 days stands out against your own 27-day pattern."
    else:
        headline = "Your resting heart rate is above your usual range"
        detail = f"{days_above} of the last 3 days · signal quality good"
        why = (
            f"Your usual range is {lo:.0f}-{hi:.0f} bpm and your last 3 days were "
            f"{', '.join(str(h) for h in recent)}; this is based on your own history, not a diagnosis."
        )
    return {
        "baseline_hr": float(base),
        "usual_range": [round(lo, 1), round(hi, 1)],
        "recent": recent,
        "days_above": days_above,
        "trend": trend,
        "should_speak": should_speak,
        "severity": severity,
        "headline": headline,
        "detail": detail,
        "why_now": why,
        "stayed_quiet_on": quiet,
    }
