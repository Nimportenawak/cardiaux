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
    assert j["speak"] and j["source"] == "template" and "60-second" in j["message"]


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


def test_book():
    j = client.post("/agent/book", json={"slot": "Today 15:30", "reason": "r"}).json()
    assert j["ok"] and j["confirmation"].startswith("DEMO-")


def test_limits():
    assert client.post("/agent/chat", json={"messages": [{"role": "user", "content": "x"}] * 21}).status_code == 422
    assert chat("x" * 2001).status_code == 422
    assert client.post("/agent/chat", json={"messages": []}).status_code == 422
