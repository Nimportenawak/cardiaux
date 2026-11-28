from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend import agent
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


class BookRequest(BaseModel):
    slot: str = Field(max_length=100)
    reason: str = Field(max_length=300)


@router.get("/nudge")
def get_nudge():
    return agent.nudge(get_settings())


@router.post("/chat")
def post_chat(req: ChatRequest):
    return agent.chat(
        [m.model_dump() for m in req.messages],
        req.checkup.model_dump() if req.checkup else None,
        get_settings(),
    )


@router.post("/book")
def post_book(req: BookRequest):
    return agent.book(req.slot, req.reason)
