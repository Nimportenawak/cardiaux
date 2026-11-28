from typing import Literal

from backend.mo_content import NAME_OVERRIDE
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend import agent, mo_content
from backend.config import get_settings

router = APIRouter(prefix="/agent", tags=["agent"])


class Msg(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=2000)


class Checkup(BaseModel):
    bpm: int = Field(ge=20, le=250)
    source: Literal["airpods", "garmin"]
    seconds: int = Field(ge=0, le=600)
    samples: int = Field(ge=0, le=100000)


class ChatRequest(BaseModel):
    messages: list[Msg] = Field(min_length=1, max_length=20)
    checkup: Checkup | None = None
    checkin: dict | None = None
    intent: Literal["exercise_plan", "meal_plan", "doctor_questions", "book"] | None = None
    answers: dict[str, str] | None = None


class BookRequest(BaseModel):
    action_id: str = Field(max_length=100)
    slot: str = Field(max_length=100)
    reason: str = Field(max_length=300)


@router.get("/nudge")
def get_nudge():
    return agent.nudge(get_settings())


def _name_from(checkin: dict | None) -> str | None:
    n = ((checkin or {}).get("person") or {}).get("name")
    return str(n)[:30] if n else None


@router.post("/chat")
def post_chat(req: ChatRequest):
    NAME_OVERRIDE.set(_name_from(req.checkin))
    return agent.chat(
        [m.model_dump() for m in req.messages],
        req.checkup.model_dump() if req.checkup else None,
        get_settings(),
        checkin=req.checkin,
        mo_intent=req.intent,
        answers=req.answers,
    )


class RecordRequest(BaseModel):
    checkin: dict
    answers: dict[str, str] = Field(default_factory=dict)


@router.post("/record")
def post_record(req: RecordRequest):
    NAME_OVERRIDE.set(_name_from(req.checkin))
    return {"text": mo_content.record_text(req.checkin, req.answers)}


@router.post("/book")
def post_book(req: BookRequest):
    res = agent.book(req.action_id, req.slot, req.reason)
    if res is None:
        raise HTTPException(status_code=404, detail="Unknown action_id")
    return res


class DeclineRequest(BaseModel):
    action_id: str = Field(max_length=100)


@router.post("/decline")
def post_decline(req: DeclineRequest):
    if not agent.decline(req.action_id):
        raise HTTPException(status_code=404, detail="Unknown action_id")
    return {"ok": True}


@router.get("/memory")
def get_memory():
    return {"items": agent.memory_items()}


@router.delete("/memory/{item_id}")
def delete_memory(item_id: str):
    if not agent.forget(item_id):
        raise HTTPException(status_code=404, detail="Unknown memory item")
    return {"ok": True}


@router.get("/activity")
def get_activity():
    return {"items": agent.activity_items()}


@router.get("/ideas")
def get_ideas():
    return {"items": agent.ideas()}
