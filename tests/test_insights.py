import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.claude_client import generate_report
from backend.config import Settings
from backend.main import app
from backend.schemas import Evidence

FIXTURE = json.loads(Path("demo_fixtures/evidence_fixture.json").read_text())
client = TestClient(app)


def settings(enabled=True):
    return Settings("test", "https://gw.example", "k", "claude-sonnet", enabled)


class FakeClient:
    def __init__(self, text=None, exc=None):
        self._text, self._exc = text, exc
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        assert kwargs["max_tokens"] <= 500
        if self._exc:
            raise self._exc
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self._text)])


GOOD = {
    "summary": "Resting HR is above baseline.",
    "observations": ["78 vs 62 bpm"],
    "possible_explanations": ["Less sleep could contribute."],
    "recommended_next_steps": ["Repeat a resting measurement."],
    "limitations": ["Not a diagnosis."],
    "urgency": "routine",
    "source_mode": "fixture",
}


def test_endpoint_without_credentials_returns_template(monkeypatch):
    monkeypatch.delenv("HACKATHON_AI_KEY", raising=False)
    monkeypatch.delenv("HACKATHON_AI_BASE_URL", raising=False)
    r = client.post("/insights/generate", json=FIXTURE)
    assert r.status_code == 200
    assert r.json()["report_source"] == "template"
    assert r.json()["source_mode"] == "fixture"


def test_valid_response_accepted():
    ev = Evidence(**FIXTURE)
    out = generate_report(ev, settings(), FakeClient(text=json.dumps(GOOD)))
    assert out.report_source == "claude"


def test_fenced_json_accepted():
    ev = Evidence(**FIXTURE)
    out = generate_report(ev, settings(), FakeClient(text="```json\n" + json.dumps(GOOD) + "\n```"))
    assert out.report_source == "claude"


@pytest.mark.parametrize("text", ["not json", json.dumps({**GOOD, "extra": 1}), json.dumps({**GOOD, "urgency": "panic"})])
def test_malformed_output_falls_back(text):
    out = generate_report(Evidence(**FIXTURE), settings(), FakeClient(text=text))
    assert out.report_source == "template"


def test_timeout_falls_back():
    out = generate_report(Evidence(**FIXTURE), settings(), FakeClient(exc=TimeoutError()))
    assert out.report_source == "template"


def test_source_mode_mismatch_rejected():
    bad = {**GOOD, "source_mode": "live"}
    out = generate_report(Evidence(**FIXTURE), settings(), FakeClient(text=json.dumps(bad)))
    assert out.report_source == "template"
    assert out.source_mode == "fixture"


def test_extra_evidence_keys_rejected():
    r = client.post("/insights/generate", json={**FIXTURE, "raw_waveform": [1, 2]})
    assert r.status_code == 422
