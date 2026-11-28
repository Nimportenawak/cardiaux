from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SourceMode = Literal["synthetic", "live", "replay", "fixture"]
Urgency = Literal["routine", "seek_medical_advice", "urgent_help", "inconclusive"]


class HealthResponse(BaseModel):
    status: str
    version: str
    app_env: str
    cloud_ai_configured: bool


class Baseline(BaseModel):
    resting_hr_bpm: float | None = None
    sleep_hours: float | None = None
    valid_days: int | None = None


class Recent(BaseModel):
    resting_hr_bpm: float | None = None
    sleep_hours: float | None = None
    duration_days: int | None = None


class EvidenceEvent(BaseModel):
    reason: str = Field(max_length=100)
    delta_bpm: float | None = None


class Evidence(BaseModel):
    """Small, provenance-labelled evidence object. No raw signals, no identifiers."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"
    context_id: str = Field(max_length=80)
    source_mode: SourceMode
    as_of: str | None = None
    baseline: Baseline | None = None
    recent: Recent | None = None
    event: EvidenceEvent | None = None
    limitations: list[str] = Field(default_factory=list, max_length=10)


class InsightReport(BaseModel):
    """Structured report. Extra keys from the model are rejected."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(max_length=400)
    observations: list[str] = Field(max_length=6)
    possible_explanations: list[str] = Field(max_length=4)
    recommended_next_steps: list[str] = Field(max_length=5)
    limitations: list[str] = Field(max_length=5)
    urgency: Urgency
    source_mode: SourceMode


class InsightResponse(InsightReport):
    report_source: Literal["claude", "template"]
