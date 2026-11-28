"""Heart Health Score: rules decide (docs/HOW_IT_WORKS.md section 3). Heart-rate features only."""
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from backend import thryve

ROOT = Path(__file__).resolve().parent.parent
PEOPLE = {"U0117": "demo_fixtures/profile_tom.json"}
EMPTY_FLAGS = {k: False for k in ("beta_blocker", "rate_lowering", "heart_failure", "af", "pacemaker", "diabetes",
                                  "pregnancy", "rate_raising", "heart_condition", "high_bp", "high_cholesterol")}
CHANGE_LOSS = [0, 10, 25, 45]


def load_profile(person: str) -> dict:
    p = PEOPLE.get(person)
    if p and (ROOT / p).exists():
        return json.loads((ROOT / p).read_text())
    return {"name": person, "age": None, "flags": {}, "risk": {}}


def _flags(profile: dict) -> dict:
    return {**EMPTY_FLAGS, **(profile.get("flags") or {})}


def risk_tier(profile: dict) -> tuple[str, list[str]]:
    f, r = _flags(profile), profile.get("risk") or {}
    why = []
    if f["heart_condition"] or f["heart_failure"] or f["af"] or f["pacemaker"]:
        why.append("known heart condition")
    factors = []
    if (profile.get("age") or 0) >= 55:
        factors.append("age 55+")
    if r.get("smoker"):
        factors.append("smoker")
    elif r.get("ex_smoker_quit_year") and date.today().year - r["ex_smoker_quit_year"] <= 5:
        factors.append("recent ex-smoker")
    if f["diabetes"]:
        factors.append("diabetes")
    if f["high_bp"]:
        factors.append("high blood pressure")
    if f["high_cholesterol"]:
        factors.append("high cholesterol")
    if r.get("family_early_heart_disease"):
        factors.append("early heart disease in the family")
    if (r.get("alcohol_units_week") or 0) > 14:
        factors.append("heavy drinking")
    if len(factors) >= 2:
        why.append("risk factors: " + ", ".join(factors))
    return ("higher" if why else "standard"), why


def _band(spreads: float, rise: float, edges: tuple) -> int:
    """0..3 band; a rise under 5 bpm loses nothing."""
    if rise < 5:
        return 0
    a, b, c = edges
    return 0 if spreads < a else 1 if spreads < b else 2 if spreads < c else 3


def _level_loss(hr: float, f: dict) -> tuple[int, str]:
    if f["af"]:
        return (0 if hr < 80 else 12 if hr <= 110 else 30), "AF rate targets"
    shift, note = 0, ""
    if f["beta_blocker"] or f["rate_lowering"]:
        shift += 10
        note = "bands moved down 10 bpm (rate-lowering medicine)"
    if f["pregnancy"] or f["rate_raising"]:
        shift -= 10
        note = "bands moved up 10 bpm"
    e = hr + shift
    return (0 if e < 60 else 5 if e < 70 else 12 if e < 80 else 22 if e < 90 else 30), note


def _usual(data: dict, day: date, pregnancy: bool) -> tuple[list, float | None, float]:
    n = 14 if pregnancy else 28
    days = [(day - timedelta(days=k)) for k in range(n + 2, 2, -1)]
    series = [(d.isoformat(), thryve.resting_hr(data, d.isoformat())) for d in days]
    vals = [v for _, v in series if v is not None]
    if len(vals) < max(10, n // 2):
        return series, None, 1.5
    med = float(np.median(vals))
    mad = float(np.median(np.abs(np.array(vals) - med))) * 1.4826
    return series, med, max(mad, 1.5)


def _no_verdict(person: str, name: str, source: str, day: str, why: str) -> dict:
    return {"person": {"id": person, "name": name, "source": source}, "date": day, "score": None,
            "colour": "no_verdict", "rule": "too_little_data", "rule_text": why, "risk_tier": "standard",
            "lines": {"green": 75, "amber": 50}, "parts": [], "features": {}, "last24h": [],
            "baseline_28d": [], "adjustments": [], "doctor_areas": [], "should_book": False}


def compute(person: str = "U0117", day: str = "2025-10-22", profile: dict | None = None, data: dict | None = None,
            _streak: bool = True) -> dict:
    profile = profile if profile is not None else load_profile(person)
    name = profile.get("name") or person
    data = data if data is not None else thryve.load_person(person)
    if data is None:
        return _no_verdict(person, name, "thryve", day, "No heart rate data for this person.")
    src = data["source"]
    f = _flags(profile)
    d0 = date.fromisoformat(day)
    pts = data["epochs"].get(day, [])
    r0 = thryve.resting_hr(data, day)
    series, usual, spread = _usual(data, d0, f["pregnancy"])
    r3s = [thryve.resting_hr(data, (d0 - timedelta(days=k)).isoformat()) for k in (0, 1, 2)]
    if r0 is None or usual is None or any(v is None for v in r3s):
        return _no_verdict(person, name, src, day, "Not enough heart rate data yet to judge. "
                           "Mo will not call this green without it.")
    r3 = float(np.mean(r3s))
    day_hr, night_hr = thryve.day_night(data, day)
    dip_src = day
    for k in (1, 2, 3):  # no night in the last 24 h (data gap): use the latest night within 3 days
        if day_hr is not None:
            break
        dip_src = (d0 - timedelta(days=k)).isoformat()
        day_hr, night_hr = thryve.day_night(data, dip_src)
    has_dip = day_hr is not None and not f["pacemaker"]
    dip_pct = (day_hr - night_hr) / day_hr * 100 if day_hr else None
    dips = []
    for k in range(3, 31):
        a, b = thryve.day_night(data, (d0 - timedelta(days=k)).isoformat())
        if a:
            dips.append((a - b) / a * 100)
    usual_dip = float(np.median(dips)) if len(dips) >= 7 else None

    hf = f["heart_failure"]
    edges = (1, 1.5, 2) if hf else (1, 1.5, 2.5)
    rise3 = r3 - usual
    spreads3 = rise3 / spread
    band = _band(spreads3, rise3, edges)
    if (f["beta_blocker"] or f["rate_lowering"]) and band > 0:
        band = min(3, band + 1)
    c_loss = CHANGE_LOSS[band]
    l_loss, l_note = _level_loss(r3, f)
    adjustments = []
    if l_note:
        adjustments.append(l_note)
    if f["beta_blocker"] or f["rate_lowering"]:
        adjustments.append("a rise from normal counts one band higher (rate-lowering medicine)")
    if hf:
        adjustments.append("heart failure: change bands 1, 1.5, 2 spreads; red if over 2 spreads for 2 days")
    if f["pregnancy"]:
        adjustments.append("pregnancy: normal taken from the last 14 days")
    if f["af"]:
        adjustments.append("atrial fibrillation: level judged against AF rate targets (rhythm never commented on)")
    if f["diabetes"]:
        adjustments.append("diabetes: night dip judged against your own usual dip only")
    if f["pacemaker"]:
        adjustments.append("pacemaker: only the change is scored, rescaled to 100")

    d_loss, d_detail = 0, "not enough night data"
    if has_dip and dip_pct is not None:
        general = 0 if dip_pct >= 10 else 12 if dip_pct >= 5 else 25
        personal = 0
        if usual_dip is not None and usual_dip - dip_pct >= 5:
            personal = max(12, general)
        d_loss = personal if f["diabetes"] else max(general, personal)
        d_detail = f"dip {dip_pct:.0f}%" + (f" (usual {usual_dip:.0f}%)" if usual_dip is not None else "")
        if dip_src != day:
            d_detail += f", from {dip_src}"

    change_detail = f"3-day resting {r3:.0f} vs usual {usual:.0f} ({rise3:+.0f}), {spreads3:.1f} spreads"
    level_detail = f"3-day resting {r3:.0f} bpm" + (f"; {l_note}" if l_note else "")
    if f["pacemaker"]:
        c_loss = int(round(c_loss / 45 * 100))
        parts = [{"id": "change", "label": "Change from your own normal", "lost": c_loss, "max": 100,
                  "detail": change_detail},
                 {"id": "level", "label": "Resting heart rate level", "lost": 0, "max": 0,
                  "detail": "not scored with a pacemaker"},
                 {"id": "dip", "label": "Night-time dip", "lost": 0, "max": 0,
                  "detail": "not scored with a pacemaker"}]
    else:
        parts = [{"id": "change", "label": "Change from your own normal", "lost": c_loss, "max": 45,
                  "detail": change_detail},
                 {"id": "level", "label": "Resting heart rate level", "lost": l_loss, "max": 30,
                  "detail": level_detail},
                 {"id": "dip", "label": "Night-time dip", "lost": d_loss, "max": 25, "detail": d_detail}]
    score = max(0, 100 - sum(p["lost"] for p in parts))

    tier, why = risk_tier(profile)
    green_line, amber_line = (80, 60) if tier == "higher" else (75, 50)
    if tier == "higher":
        adjustments.insert(0, "higher risk: stricter colour lines (" + "; ".join(why) + ")")

    need, thr = (2, 2.0) if hf else (3, 2.5)
    over = [(r3s[k] - usual >= 5) for k in range(need)]
    over_avg = (sum(r3s[:need]) / need - usual) / spread > thr
    tachy = r0 > 100 and not (usual > 100 and abs(rise3) < 5)
    if tachy:
        colour, rule = "red", "tachycardia"
        rule_text = f"Resting heart rate {r0} bpm is above 100 bpm and not your normal."
    elif all(over) and over_avg:
        colour, rule = "red", ("over_2_spreads_2_days" if hf else "over_2_5_spreads_3_days")
        rule_text = f"Resting heart rate more than {thr:g} spreads above your own normal for {need} days in a row."
    elif score >= green_line:
        colour, rule, rule_text = "green", "score_green", f"Score {score} is on or above the green line ({green_line})."
    elif score >= amber_line:
        colour, rule, rule_text = "amber", "score_amber", f"Score {score} is between {amber_line} and {green_line - 1}."
    else:
        colour, rule, rule_text = "red", "score_below_red_line", f"Score {score} is under the red line ({amber_line})."

    areas = []
    if colour != "green":
        areas = ["breathlessness", "palpitations"]
        if tier == "higher" or tachy:
            areas.append("risk_factors")
    should_book = colour == "red"
    if colour == "amber" and _streak:
        k_days = 2 if tier == "higher" else 3
        prev = [compute(person, (d0 - timedelta(days=k)).isoformat(), profile, data, False)["colour"]
                for k in range(1, k_days)]
        should_book = all(c == "amber" for c in prev)

    feats = {"resting_hr": r0, "resting_3d": round(r3, 1), "usual_resting": round(usual, 1),
             "spread": round(spread, 2), "day_hr": round(day_hr, 1) if day_hr else None,
             "night_hr": round(night_hr, 1) if night_hr else None,
             "dip_pct": round(dip_pct, 1) if dip_pct is not None else None,
             "usual_dip_pct": round(usual_dip, 1) if usual_dip is not None else None,
             "avg_24h": round(float(np.mean([v for _, v in pts])), 1) if pts else None,
             "peak_24h": max((v for _, v in pts), default=None)}
    return {"person": {"id": person, "name": name, "source": src}, "date": day, "score": int(score),
            "colour": colour, "rule": rule, "rule_text": rule_text, "risk_tier": tier,
            "lines": {"green": green_line, "amber": amber_line}, "parts": parts, "features": feats,
            "last24h": [{"t": t.strftime("%Y-%m-%dT%H:%M"), "hr": v} for t, v in pts],
            "baseline_28d": [{"day": d, "resting_hr": v} for d, v in series[-28:] if v is not None],
            "adjustments": adjustments, "doctor_areas": areas, "should_book": should_book}
