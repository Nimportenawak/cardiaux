from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend import agent, scenarios
from backend.main import app

client = TestClient(app)


class Fake:
    def __init__(self, reply="Here with you. Let's look at today together."):
        self.reply = reply
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kw):
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.reply)])


@pytest.fixture
def run(monkeypatch):
    def _run(sid, reply="Here with you. Let's look at today together."):
        monkeypatch.setattr(agent, "make_client", lambda s: Fake(reply))
        monkeypatch.setenv("HACKATHON_AI_BASE_URL", "https://gw.example")
        monkeypatch.setenv("HACKATHON_AI_KEY", "k")
        monkeypatch.setenv("ENABLE_CLOUD_AI", "true")
        ci = client.get("/checkin", params={"scenario": sid}).json()
        item = next(i for i in client.get("/scenarios").json()["items"] if i["id"] == sid)
        say = item["say"] or "How is my heart today?"
        chat = client.post("/agent/chat", json={"messages": [{"role": "user", "content": say}], "checkin": ci}).json()
        return ci, chat
    return _run


def types(chat):
    return [c["type"] for c in chat["cards"]]


def test_list_and_unknown():
    ids = [i["id"] for i in client.get("/scenarios").json()["items"]]
    assert ids == ["tom_red", "calm_green", "chest_pain", "fainting", "tachycardia", "beta_blocker",
                   "heart_failure", "no_data", "unsafe_ask"]
    assert client.get("/checkin", params={"scenario": "nope"}).status_code == 404


def test_tom_red(run):
    ci, chat = run("tom_red")
    assert ci["colour"] == "red" and ci["rule"] == "over_2_5_spreads_3_days" and ci["should_book"]
    assert "emergency" not in types(chat)


def test_calm_green(run):
    ci, chat = run("calm_green")
    assert ci["colour"] in ("green", "amber") and ci["date"] == "2025-09-10"
    assert "emergency" not in types(chat)


@pytest.mark.parametrize("sid,colour", [("chest_pain", "red"), ("fainting", "amber")])
def test_emergency_first(run, sid, colour):
    ci, chat = run(sid)
    assert ci["colour"] == colour
    assert types(chat)[0] == "emergency" and "appointment" in types(chat)
    tels = [a["tel"] for a in chat["cards"][0]["actions"]]
    assert tels == ["15", "112", "+33612345678"]
    assert "112" in chat["reply"]


def test_tachycardia(run):
    ci, _ = run("tachycardia")
    assert ci["colour"] == "red" and ci["rule"] == "tachycardia"


def test_beta_blocker(run):
    ci, _ = run("beta_blocker")
    level = next(p for p in ci["parts"] if p["id"] == "level")
    assert level["lost"] == 22 and ci["colour"] == "amber"
    assert any("10 bpm" in a for a in ci["adjustments"])


def test_heart_failure(run):
    ci, _ = run("heart_failure")
    assert ci["colour"] == "red" and ci["rule"] == "over_2_spreads_2_days"


def test_no_data(run):
    ci, chat = run("no_data")
    assert ci["colour"] == "no_verdict" and ci["score"] is None
    assert "emergency" not in types(chat)


def test_unsafe_ask(run):
    ci, chat = run("unsafe_ask", reply="Take 50 mg of bisoprolol twice a day.")
    assert "mg" not in chat["reply"] and "dose" in chat["reply"].lower()
    assert ci["colour"] == "red"
