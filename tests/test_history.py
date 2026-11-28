from datetime import date

from backend.history import assess, load_history, usual_range


def _hist(rhr):
    return {"days": [{"date": "x", "resting_hr": h, "sleep_h": 7.0, "steps": 8000, "hrv_ms": 50} for h in rhr]}


def test_demo_data_watch():
    h = load_history()
    assert h["name"] == "Alex" and h["source"] == "simulated" and len(h["days"]) == 30
    assert h["days"][-1]["date"] == date.today().isoformat()
    a = assess(h)
    assert a["should_speak"] is True and a["severity"] == "watch"
    assert a["headline"] == "Your resting heart rate is above your usual range"
    assert a["detail"] == "3 of the last 3 days · signal quality good"
    assert a["recent"] == [71, 74, 70] and a["trend"] == "above"
    assert any("sleep" in s for s in a["stayed_quiet_on"])


def test_calm_is_quiet():
    a = assess(_hist([61, 62, 60, 63] * 7 + [61, 62, 60]))
    assert a["should_speak"] is False and a["severity"] == "none"


def test_see_doctor():
    a = assess(_hist([60] * 27 + [80, 80, 80]))
    assert a["days_above"] == 3 and a["severity"] == "see_doctor"


def test_urgent():
    a = assess(load_history(), today_resting_hr=125)
    assert a["severity"] == "urgent" and a["should_speak"]
    assert assess(_hist([60] * 30), today_resting_hr=38)["severity"] == "urgent"


def test_usual_range_math():
    med, lo, hi = usual_range([60] * 27)
    assert (med, lo, hi) == (60, 55, 65)
    med, lo, hi = usual_range([50, 60, 70] * 9)
    assert med == 60 and abs(hi - (60 + 1.5 * 10 * 1.4826)) < 1e-6
