"""Deterministic content for Cardiaux: doctor's questions, record, plans and slots.

Rules choose everything here; Claude only adds one or two warm sentences around it.
The question bank is written from UK guidance (NICE CG95, NG106, NG196/CKS, CG109, NG238, NG136).
Wellness only: no diagnosis, no medicine advice.
"""
import json
import os
from pathlib import Path

DEFAULT_PROFILE = {
    "name": "Tom",
    "family_history": "father had a heart attack at 52",
    "smoking": "ex-smoker, quit 2023",
    "medicines": [],
    "conditions": [],
    "work": "night shifts this week",
    "alcohol_units_week": 10,
    "diet": "vegetarian",
    "exercise_minutes_day": 20,
    "gym": False,
    "cook_minutes": 15,
}

MAX_QUESTIONS = 3
MAX_FIELD = 100


import contextvars

# The name the person gave at onboarding (sent in the check-in). It wins over the demo profile,
# so the chat, the appointment card and the record all use the same name.
NAME_OVERRIDE: contextvars.ContextVar = contextvars.ContextVar("name_override", default=None)


def load_profile() -> dict:
    p = Path(os.environ.get("MO_PROFILE", "demo_fixtures/profile_tom.json"))
    out = dict(DEFAULT_PROFILE)
    try:
        raw = json.loads(p.read_text())
    except Exception:
        if NAME_OVERRIDE.get():
            out["name"] = NAME_OVERRIDE.get()
        return out
    st, rk, fl = raw.get("story") or {}, raw.get("risk") or {}, raw.get("flags") or {}
    meds = st.get("medicines")
    out.update({
        "name": NAME_OVERRIDE.get() or raw.get("name", out["name"]),
        "family_history": st.get("family", out["family_history"]),
        "work": st.get("work", out["work"]),
        "diet": st.get("diet", out["diet"]),
        "exercise_minutes_day": st.get("exercise_minutes_per_day", out["exercise_minutes_day"]),
        "gym": st.get("gym", out["gym"]),
        "cook_minutes": st.get("cook_minutes", out["cook_minutes"]),
        "alcohol_units_week": rk.get("alcohol_units_week", out["alcohol_units_week"]),
        "medicines": [] if not meds or str(meds).lower() == "none" else [str(meds)],
        "conditions": [k.replace("_", " ") for k, v in fl.items() if v],
        "emergency_contact": raw.get("emergency_contact"),
    })
    if rk.get("ex_smoker_quit_year"):
        out["smoking"] = f"ex-smoker, quit {rk['ex_smoker_quit_year']}"
    elif rk.get("smoker"):
        out["smoking"] = "current smoker"
    return out


# --- doctor's questions -------------------------------------------------------------------
# id -> area, source guidance, short label for the record, text, options
BANK = {
    "chest_pain": {"area": "chest_pain", "source": "NICE CG95 (SOCRATES)", "short": "Chest pain",
                   "text": "Have you had any chest pain or tightness? Think where it is, what it feels like and what sets it off.",
                   "options": ["No", "Yes, when I exert myself", "Yes, even at rest"]},
    "breathless": {"area": "breathlessness", "source": "NICE NG106 (NYHA-like grading)", "short": "Breathlessness",
                   "text": "How breathless do you get on everyday things?",
                   "options": ["Not breathless", "Only on stairs or hills", "Walking on the flat", "At rest or when talking"]},
    "orthopnoea": {"area": "breathlessness", "source": "NICE NG106 (orthopnoea, PND)", "short": "Pillows or waking breathless",
                   "text": "Do you need extra pillows to sleep, or wake up at night short of breath?",
                   "options": ["No", "Extra pillows", "Wake up breathless", "Both"]},
    "ankle_swelling": {"area": "breathlessness", "source": "NICE NG106 (ankle swelling, weight gain)", "short": "Ankle swelling or weight gain",
                       "text": "Have your ankles swollen, or have you put on weight quickly?",
                       "options": ["No", "Swollen ankles", "Quick weight gain", "Both"]},
    "palpitations": {"area": "palpitations", "source": "NICE NG196 and CKS Palpitations", "short": "Palpitations",
                     "text": "Have you felt your heart racing, pounding or skipping beats?",
                     "options": ["No", "Brief flutters", "Racing for minutes", "Racing with dizziness"]},
    "fainting": {"area": "fainting", "source": "NICE CG109", "short": "Fainting",
                 "text": "Have you fainted or nearly fainted?",
                 "options": ["No", "Light-headed", "Nearly fainted", "Fainted"]},
    "risk_bp": {"area": "risk_factors", "source": "NICE NG136 and NG238", "short": "Blood pressure and cholesterol",
                "text": "Have your blood pressure and cholesterol been checked in the last year?",
                "options": ["Both checked", "Not checked", "Don't know"]},
    "recent_changes": {"area": "risk_factors", "source": "NICE NG238 (medicines, social history)", "short": "Recent changes",
                       "text": "Has anything changed lately?",
                       "options": ["Less sleep", "More alcohol or caffeine", "More stress", "A new medicine", "Nothing"]},
}
AREA_ORDER = ["chest_pain", "breathlessness", "palpitations", "fainting", "risk_factors"]
AREA_IDS = {a: [k for k, v in BANK.items() if v["area"] == a] for a in AREA_ORDER}
# answers that mean "get help now" (code, not Claude, decides)
URGENT_ANSWERS = {("chest_pain", "Yes, even at rest"), ("breathless", "At rest or when talking"),
                  ("fainting", "Fainted"), ("palpitations", "Racing with dizziness")}


def areas_for(checkin: dict) -> list[str]:
    areas = [a for a in (checkin.get("doctor_areas") or []) if a in AREA_IDS]
    if checkin.get("colour") == "red" and "chest_pain" not in areas:
        areas.insert(0, "chest_pain")  # red always screens for chest pain first
    return areas


def pick_questions(checkin: dict, answered: dict | None = None) -> list[dict]:
    """At most 3 questions for amber/red, round-robin over the areas the rules chose."""
    if (checkin or {}).get("colour") not in ("amber", "red"):
        return []
    answered = answered or {}
    queues = [[q for q in AREA_IDS[a] if q not in answered] for a in areas_for(checkin)]
    out: list[str] = []
    depth = 0
    while len(out) < MAX_QUESTIONS and any(depth < len(q) for q in queues):
        for q in queues:
            if depth < len(q) and len(out) < MAX_QUESTIONS:
                out.append(q[depth])
        depth += 1
    return [{"id": i, "text": BANK[i]["text"], "options": list(BANK[i]["options"])} for i in out]


def questions_card(checkin: dict, answered: dict | None = None) -> dict | None:
    qs = pick_questions(checkin, answered)
    if not qs:
        return None
    return {"type": "questions", "title": "Questions a doctor would ask", "questions": qs}


def clean_answers(answers: dict | None) -> dict:
    """Keep only known question ids with one of their listed options."""
    out = {}
    for k, v in (answers or {}).items():
        if k in BANK and isinstance(v, str) and v in BANK[k]["options"]:
            out[k] = v
    return out


def urgent_answer(answers: dict | None) -> bool:
    return any((k, v) in URGENT_ANSWERS for k, v in clean_answers(answers).items())


# --- record --------------------------------------------------------------------------------
def _f(checkin: dict) -> dict:
    return checkin.get("features") or {}


def record_text(checkin: dict, answers: dict | None, profile: dict | None = None, slot: str | None = None) -> str:
    p = profile or load_profile()
    ans = clean_answers(answers)
    f = _f(checkin)
    name = (checkin.get("person") or {}).get("name") or p.get("name", "")
    head = f"CARDIAUX RECORD, for {name}" + (f" teleconsult {slot}" if slot else "") + ". Not a diagnosis."
    r3, usual = f.get("resting_3d"), f.get("usual_resting")
    signal = "Signal: "
    if r3 is not None and usual is not None:
        signal += f"resting HR {round(r3)} bpm (3-day average), usual {round(usual)}, {round(r3 - usual):+d}."
    else:
        signal += "resting heart rate not available."
    if f.get("dip_pct") is not None:
        signal += f" Night dip {round(f['dip_pct'])}% (usual {round(f.get('usual_dip_pct') or 0)}%)."
    signal += (f" Heart Health Score {checkin.get('score')}, {checkin.get('colour')}"
               f" (rule: {checkin.get('rule_text') or checkin.get('rule')}). Risk tier: {checkin.get('risk_tier')}.")
    hpc = [f"{BANK[k]['short']}: {v.lower()}." for k, v in ans.items()]
    hpc_text = " ".join(hpc) if hpc else "Questions not answered yet."
    meds = p.get("medicines") or []
    conds = p.get("conditions") or []
    pmh = ("; ".join(conds) if conds else "none known") + ". Medicines: " + ("; ".join(meds) if meds else "none") + "."
    social = [p.get("smoking"), f"about {p['alcohol_units_week']} units of alcohol a week" if p.get("alcohol_units_week") else None,
              p.get("work")]
    if ans.get("recent_changes") and ans["recent_changes"] != "Nothing":
        social.append("recent change: " + ans["recent_changes"].lower())
    advice = ("gentle walks only until reviewed; seek urgent help for chest pain, fainting or severe breathlessness"
              if checkin.get("colour") == "red" else
              "moderate activity, sleep, less alcohol and caffeine; a check-up if it lasts")
    return "\n".join([
        head,
        signal,
        f"History of presenting complaint: {hpc_text}",
        f"Past medical history and medicines: {pmh}",
        f"Family history: {p.get('family_history') or 'none known'}.",
        "Social history: " + ", ".join(s for s in social if s) + ".",
        f"Cardiaux advised: {advice}.",
    ])


# --- booking slots ---------------------------------------------------------------------------
MOCK_CALENDAR_BUSY = ["Today 09:00-12:30", "Today 13:00-16:30", "Today 19:30-21:00"]  # mock: the free gaps give the slots
TELECONSULT_SLOTS = ["Today 17:00", "Today 18:30", "Tomorrow 08:30"]


def slot_buttons(slots: list[str], action_id: str) -> list[dict]:
    return [{"label": f"Yes, book {s.split(' ', 1)[1]}", "slot": s, "action_id": action_id} for s in slots]


# --- plans -------------------------------------------------------------------------------------
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
TALK_TEST = "Talk test: you should be able to talk but not sing. Slow down if you cannot."


def exercise_plan(checkin: dict, profile: dict | None = None) -> dict:
    p = profile or load_profile()
    mins = int(p.get("exercise_minutes_day") or 20)
    colour = checkin.get("colour")
    notes = [TALK_TEST, "No gym needed: everything here is walking or at home."]
    if p.get("medicines"):
        notes.append("Use the talk test rather than heart-rate zones, as some medicines change your heart rate.")
    if colour == "red":
        days = [{"day": d, "items": ["Gentle walk, 10 to 15 minutes, easy pace"] if d not in ("Wed", "Sun") else ["Rest day"]} for d in DAYS]
        notes = ["Gentle walking only until a doctor has seen you. No hard efforts.",
                 "Stop and get help if you get chest pain, feel faint or become very breathless."] + notes
        title = "Gentle walking until you are seen"
    else:
        hard = colour == "green"
        brisk = f"Brisk walk, {mins} minutes" if hard else f"Easy to moderate walk, {mins} minutes"
        days = []
        for d in DAYS:
            if d in ("Tue", "Fri"):
                items = [brisk, "Strength at home, 10 minutes: squats to a chair, wall push-ups"] if hard else [brisk]
            elif d == "Sun":
                items = ["Rest or a gentle stroll"]
            else:
                items = [brisk]
            days.append({"day": d, "items": items})
        notes.insert(0, "Target: 150 minutes of moderate activity a week (UK CMO 2019)" + (", plus strength twice a week." if hard else "."))
        title = "Your week of movement"
    return {"type": "plan", "title": title, "kind": "exercise", "days": days, "notes": notes}


_MEALS = [
    ("Porridge with berries and walnuts", "Chickpea and tomato salad with olive oil, wholemeal pitta", "Veg and lentil stir-fry with brown rice"),
    ("Greek yoghurt, banana and oats", "Hummus and roast pepper wrap with salad", "Tomato and white bean pasta, rocket"),
    ("Wholemeal toast, avocado and tomato", "Minestrone soup (low salt) and a slice of bread", "Egg and spinach omelette, new potatoes"),
]
SHOPPING = ["Rolled oats", "Mixed berries", "Walnuts", "Greek yoghurt", "Bananas", "Wholemeal bread and pitta", "Avocados",
            "Tomatoes", "Peppers", "Spinach and rocket", "Chickpeas and white beans (tinned, no added salt)", "Red lentils",
            "Brown rice", "Wholemeal pasta", "Eggs", "Hummus", "Olive oil", "Lemons", "Herbs and black pepper (instead of salt)"]


def meal_plan(checkin: dict, profile: dict | None = None) -> dict:
    p = profile or load_profile()
    days = []
    for i, d in enumerate(DAYS):
        b, l, di = _MEALS[i % 3]
        days.append({"day": d, "items": [f"Breakfast: {b}", f"Lunch: {l}", f"Dinner: {di}"]})
    notes = ["Mediterranean style, vegetarian, each meal about 15 minutes to cook or less.",
             "Aim for under 6 g of salt a day (about a teaspoon): flavour with herbs, lemon and pepper."]
    if (p.get("alcohol_units_week") or 0) > 0:
        notes.append("Alcohol: keep to the UK guide of 14 units a week or less, spread over days with some alcohol-free days.")
    return {"type": "plan", "title": "A week of heart-friendly vegetarian meals", "kind": "meal",
            "days": days, "notes": notes, "shopping": list(SHOPPING)}
