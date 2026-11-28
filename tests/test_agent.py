from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend import agent
from backend.main import app

client = TestClient(app)

WATCH = {"baseline_hr": 61.0, "usual_range": [55, 67], "recent": [71, 74, 70], "days_above": 2,
         "trend": "above", "should_speak": True, "severity": "watch",
         "headline": "Your resting heart rate is above your usual range",
         "detail": "2 of the last 3 days", "why_now": "why", "stayed_quiet_on": ["one-off spike"]}
SEE = {**WATCH, "severity": "see_doctor"}


def text(t):
    return SimpleNamespace(type="text", text=t)


def tool(name, inp, id="t1"):
    return SimpleNamespace(type="tool_use", id=id, name=name, input=inp)


class Fake:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kw):
        assert kw["max_tokens"] <= 600
        self.calls.append(kw)
        return SimpleNamespace(content=self.responses.pop(0))


@pytest.fixture
def setup(monkeypatch):
    def _s(assess, fake):
        monkeypatch.setattr(agent, "_assess", lambda: assess)
        monkeypatch.setattr(agent, "_history_days", lambda: [])
        monkeypatch.setattr(agent, "_live", lambda: {"bpm": 64, "source": "airpods"})
        monkeypatch.setattr(agent, "make_client", lambda s: fake)
        monkeypatch.setenv("HACKATHON_AI_BASE_URL", "https://gw.example")
        monkeypatch.setenv("HACKATHON_AI_KEY", "k")
        monkeypatch.setenv("ENABLE_CLOUD_AI", "true" if fake else "false")
    return _s


def chat(msg, checkup=None):
    return client.post("/agent/chat", json={"messages": [{"role": "user", "content": msg}], "checkup": checkup})


def test_nudge_speaks(setup):
    setup(WATCH, Fake([text("Hi, your heart looks a bit busy. Try a 60-second check-up?")]))
    j = client.get("/agent/nudge").json()
    assert j["speak"] is True and j["source"] == "claude"
    assert j["card"]["type"] == "insight"


def test_nudge_template_when_off(setup):
    setup(WATCH, None)
    j = client.get("/agent/nudge").json()
    assert j["speak"] and j["source"] == "template" and "15-second" in j["message"]


def test_nudge_quiet(setup):
    setup({**WATCH, "should_speak": False, "severity": "none"}, None)
    assert client.get("/agent/nudge").json() == {"speak": False, "message": None, "card": None}


def test_chat_tool_appointment_when_see_doctor(setup):
    fake = Fake([tool("suggest_appointment", {"reason": "Elevated resting HR", "urgency": "soon"})],
                [text("It may be worth talking to a doctor.")])
    setup(SEE, fake)
    j = chat("how is my heart?").json()
    assert j["source"] == "claude"
    cards = [c for c in j["cards"] if c["type"] == "appointment"]
    assert len(cards) == 1 and len(cards[0]["slots"]) == 3 and cards[0]["urgency"] == "soon"


def test_appointment_refused_on_watch(setup):
    fake = Fake([tool("suggest_appointment", {"reason": "x", "urgency": "soon"})], [text("Rest well.")])
    setup(WATCH, fake)
    j = chat("how is my heart?").json()
    assert j["cards"] == []
    result = fake.calls[1]["messages"][-1]["content"][0]
    assert result["is_error"] is True


def test_red_flag_forces_urgent_card(setup):
    setup(WATCH, Fake([text("Take care.")]))
    j = chat("I have chest pain").json()
    assert j["cards"][0]["type"] == "appointment" and j["cards"][0]["urgency"] == "urgent"
    assert "112" in j["reply"]


def test_red_flag_french_template(setup):
    setup(WATCH, None)
    j = chat("j'ai une douleur poitrine").json()
    assert j["source"] == "template" and "15" in j["reply"] and "urgences" in j["reply"]
    assert j["cards"][0]["urgency"] == "urgent"


def test_tool_rounds_capped(setup):
    fake = Fake(*[[tool("get_heart_summary", {})] for _ in range(3)])
    setup(WATCH, fake)
    chat("hello")
    assert len(fake.calls) <= 3


def test_claude_failure_falls_back(setup):
    class Boom:
        messages = SimpleNamespace(create=lambda **k: (_ for _ in ()).throw(RuntimeError("x")))
    setup(WATCH, Boom())
    assert chat("hello").json()["source"] == "template"


def test_book_needs_valid_action_id(setup):
    setup(SEE, None)
    assert client.post("/agent/book", json={"action_id": "nope", "slot": "Today 15:30", "reason": "r"}).status_code == 404
    card = next(c for c in chat("how is my heart?").json()["cards"] if c["type"] == "appointment")
    assert card["requires_approval"] is True and card["action_id"]
    j = client.post("/agent/book", json={"action_id": card["action_id"], "slot": card["slots"][0], "reason": "r"}).json()
    assert j["ok"] and j["confirmation"].startswith("DEMO-")
    texts = [i["text"] for i in client.get("/agent/activity").json()["items"]]
    assert any("approved" in t for t in texts) and any("Proposed" in t for t in texts)


def test_steps_in_both_modes(setup):
    setup(WATCH, Fake([text("Rest well.")]))
    j = chat("hello").json()
    assert j["source"] == "claude" and any(s["label"] == "Asked Claude via Qovery" for s in j["steps"])
    assert all(set(s) == {"label", "detail"} for s in j["steps"])
    setup(WATCH, None)
    j = chat("hello").json()
    assert j["source"] == "template" and len(j["steps"]) >= 3


def test_checkup_escalates_three_of_three(setup):
    a = {**WATCH, "days_above": 3}
    setup(a, None)
    j = chat("check-up done", {"bpm": 80, "source": "airpods", "seconds": 60, "samples": 55}).json()
    card = next(c for c in j["cards"] if c["type"] == "appointment")
    assert card["urgency"] == "soon" and card["requires_approval"] is True
    assert "approval" in j["reply"]
    setup(WATCH, None)
    j = chat("x", {"bpm": 80, "source": "airpods", "seconds": 60, "samples": 55}).json()
    assert not any(c["type"] == "appointment" for c in j["cards"])


def test_memory_forget(setup):
    setup(WATCH, None)
    chat("I prefer short answers in the evening")
    items = client.get("/agent/memory").json()["items"]
    assert any("prefer short" in i["text"] for i in items) and any("56" in i["text"] or "55" in i["text"] for i in items)
    for i in items:
        assert client.delete(f"/agent/memory/{i['id']}").status_code == 200
    assert client.get("/agent/memory").json()["items"] == []
    assert client.delete("/agent/memory/nope").status_code == 404


def test_ideas(setup):
    setup(WATCH, None)
    items = client.get("/agent/ideas").json()["items"]
    assert 3 <= len(items) <= 4 and all(i["title"] and i["prompt"] for i in items)


def test_limits():
    assert client.post("/agent/chat", json={"messages": [{"role": "user", "content": "x"}] * 21}).status_code == 422
    assert chat("x" * 2001).status_code == 422
    assert client.post("/agent/chat", json={"messages": []}).status_code == 422


def test_intent_cards_are_prepared_from_data(monkeypatch):
    from datetime import datetime
    from backend import intents
    days = [{"date": f"d{i}", "resting_hr": 61, "sleep_h": 7.4, "steps": 8800} for i in range(27)] + \
           [{"date": "x", "resting_hr": 71, "sleep_h": 6.6, "steps": 6900},
            {"date": "y", "resting_hr": 74, "sleep_h": 6.4, "steps": 6100},
            {"date": "z", "resting_hr": 70, "sleep_h": 6.5, "steps": 6400}]
    assert intents.detect("How can I keep my heart calm for the rest of the day?") == "plan_day"
    assert intents.detect("Can you give me a wind-down plan for tonight?") == "wind_down"
    assert intents.detect("Why is my resting heart rate above my usual range?") == "why_up"
    assert intents.detect("What did you notice but choose not to raise?") == "quiet"
    plan = intents.card_for("plan_day", {}, days, datetime(2026, 11, 28, 14, 5))
    assert plan["type"] == "advice" and plan["items"][0].startswith("14:15")
    assert any("22:30" in x and "6.5 h" in x for x in plan["items"])
    why = intents.card_for("why_up", {}, days, datetime(2026, 11, 28, 14, 5))
    assert "Shorter sleep" in why["items"][0] and "Less movement" in why["items"][1]


def test_output_guard_blocks_doses_and_diagnoses():
    from backend.agent import guard_output
    for bad in ["You could take 50 mg of metoprolol.", "Try to double your dose tonight.",
                "You probably have atrial fibrillation.", "Vous avez sans doute une arythmie."]:
        text, replaced = guard_output(bad, fr=bad.startswith("Vous"))
        assert replaced and "mg" not in text
    ok = "Your resting heart rate has been a little above your usual range. Let's rest tonight."
    assert guard_output(ok, fr=False) == (ok, False)


# --- Mo v4 ---
RED = {"person": {"id": "U0117", "name": "Tom", "source": "simulated"}, "date": "2025-10-22", "score": 31,
       "colour": "red", "rule": "over_2_5_spreads_3d", "rule_text": "Resting heart rate over 2.5 spreads above normal for 3 days",
       "risk_tier": "higher", "lines": {"green": 80, "amber": 60},
       "parts": [{"id": "change", "label": "Change from your own normal", "lost": 45, "max": 45, "detail": "70 vs 58"},
                 {"id": "level", "label": "Resting heart rate level", "lost": 12, "max": 30, "detail": "x"},
                 {"id": "dip", "label": "Night-time dip", "lost": 12, "max": 25, "detail": "dip 6% (usual 13%)"}],
        "features": {"resting_hr": 71, "resting_3d": 70.0, "usual_resting": 58.0, "spread": 2.9, "dip_pct": 6.0, "usual_dip_pct": 13.0},
       "adjustments": ["higher risk: stricter colour lines"], "doctor_areas": ["breathlessness", "palpitations", "risk_factors"],
       "should_book": True}
GREEN = {**RED, "colour": "green", "score": 90, "should_book": False, "doctor_areas": []}


def mo(intent=None, checkin=RED, answers=None, msg="hi"):
    body = {"messages": [{"role": "user", "content": msg}], "checkin": checkin, "intent": intent, "answers": answers}
    return client.post("/agent/chat", json=body).json()


def test_prompt_locks_colour_and_says_mo(setup):
    fake = Fake([text("Your score is 31, red. Let's look at it together.")])
    setup(WATCH, fake)
    j = mo()
    system = fake.calls[0]["system"]
    assert "You are Cardiaux" in system and "Pulse" not in system
    assert '"colour": "red"' in system and '"score": 31' in system and "Change from your own normal" in system
    assert "never change the colour" in system and "vegetarian" in system
    assert j["source"] == "claude"


def test_questions_card_red_rules(setup):
    setup(WATCH, None)
    j = mo("doctor_questions")
    card = j["cards"][0]
    assert card["type"] == "questions" and 1 <= len(card["questions"]) <= 3
    ids = [q["id"] for q in card["questions"]]
    assert ids == ["chest_pain", "breathless", "palpitations"]
    assert all(q["id"] in __import__("backend.mo_content", fromlist=["BANK"]).BANK and q["options"] for q in card["questions"])
    assert mo("doctor_questions", GREEN)["cards"] == []


def test_record_has_uk_sections():
    j = client.post("/agent/record", json={"checkin": RED, "answers": {"chest_pain": "No", "breathless": "Only on stairs or hills", "bogus": "x"}}).json()
    t = j["text"]
    assert t.startswith("CARDIAUX RECORD") and "Not a diagnosis" in t
    for s in ("Signal:", "History of presenting complaint:", "Past medical history", "Family history:", "Social history:", "Cardiaux advised:"):
        assert s in t
    assert "Heart Health Score 31, red" in t and "heart attack at 52" in t and "bogus" not in t.lower()


def test_exercise_plan_red_is_gentle_walking(setup):
    setup(WATCH, None)
    card = mo("exercise_plan")["cards"][0]
    assert card["type"] == "plan" and card["kind"] == "exercise" and len(card["days"]) == 7
    items = " ".join(i for d in card["days"] for i in d["items"]).lower()
    assert "gentle walk" in items and "brisk" not in items and "strength" not in items
    assert "until a doctor has seen you" in " ".join(card["notes"])
    green = mo("exercise_plan", GREEN)["cards"][0]
    assert "brisk" in " ".join(i for d in green["days"] for i in d["items"]).lower()


def test_meal_plan_vegetarian_with_shopping(setup):
    setup(WATCH, None)
    card = mo("meal_plan")["cards"][0]
    assert card["kind"] == "meal" and card["shopping"] and len(card["days"]) == 7
    text_ = " ".join(i for d in card["days"] for i in d["items"]).lower()
    assert not any(w in text_ for w in ("chicken", "beef", "pork", "fish", "tuna", "salmon", "bacon", "ham "))
    assert any("6 g" in n for n in card["notes"]) and any("Alcohol" in n for n in card["notes"])


def test_book_needs_slot_button_action_id(setup):
    setup(WATCH, None)
    card = mo("book")["cards"][0]
    assert card["type"] == "appointment" and 2 <= len(card["buttons"]) <= 3 and card["requires_approval"]
    assert card["buttons"][0]["label"] == "Yes, book 17:00"
    assert client.post("/agent/book", json={"action_id": "act-fake", "slot": "Today 17:00", "reason": "r"}).status_code == 404
    b = card["buttons"][0]
    j = client.post("/agent/book", json={"action_id": b["action_id"], "slot": b["slot"], "reason": "r"}).json()
    assert j["ok"] and j["confirmation"].startswith("DEMO-")
    assert j["record"].startswith("CARDIAUX RECORD") and "Today 17:00" in j["record"] and "Not a diagnosis" in j["record"]


def test_no_booking_card_on_green_and_claude_cannot_book(setup):
    setup(WATCH, None)
    j = mo("book", GREEN)
    assert not any(c["type"] == "appointment" for c in j["cards"])
    fake = Fake([tool("suggest_appointment", {"reason": "x", "urgency": "soon"})], [text("All good.")])
    setup(WATCH, fake)
    j = mo(None, GREEN)
    assert not any(c["type"] == "appointment" for c in j["cards"])
    assert fake.calls[1]["messages"][-1]["content"][0]["is_error"] is True


def test_urgent_answer_triggers_emergency_line(setup):
    setup(WATCH, None)
    j = mo("doctor_questions", answers={"chest_pain": "Yes, even at rest"})
    assert "112" in j["reply"]


def test_mo_output_guard_still_applies(setup):
    setup(WATCH, Fake([text("You could take 50 mg of something.")]))
    j = mo("exercise_plan")
    assert "mg" not in j["reply"]
