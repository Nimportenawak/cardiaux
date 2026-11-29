import asyncio
import hmac
import json
import time
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.config import get_settings
from backend.live_state import state

router = APIRouter()

_F = dict(allow_inf_nan=False)


class Sample(BaseModel):
    t: float = Field(**_F)
    ax: float = Field(**_F)
    ay: float = Field(**_F)
    az: float = Field(**_F)
    rx: float = Field(**_F)
    ry: float = Field(**_F)
    rz: float = Field(**_F)
    qx: float = Field(**_F)
    qy: float = Field(**_F)
    qz: float = Field(**_F)
    qw: float = Field(**_F)


class MotionBatch(BaseModel):
    device: str = Field(max_length=64)
    samples: list[Sample] = Field(max_length=500)


class StatusBody(BaseModel):
    device: str = Field(max_length=64)
    connected: bool | None = None  # old clients
    app: str | None = Field(default=None, max_length=64)
    state: Literal["no_airpods", "not_supported", "not_in_ears", "streaming"] | None = None
    device_name: str | None = Field(default=None, max_length=128)
    rate_hz: float | None = Field(default=None, ge=0, le=1000, allow_inf_nan=False)
    motion_active: bool | None = None


class HrBody(BaseModel):
    bpm: int = Field(ge=30, le=220)
    source: Literal["manual", "garmin-ble"]


def _check_token(authorization: str | None) -> None:
    expected = get_settings().ingest_token
    if not expected:
        raise HTTPException(status_code=503, detail="ingest disabled")
    prefix = "Bearer "
    given = authorization[len(prefix):] if authorization and authorization.startswith(prefix) else ""
    if not hmac.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="invalid token")


@router.post("/ingest/motion")
def ingest_motion(body: MotionBatch, authorization: str | None = Header(default=None)):
    _check_token(authorization)
    n = state.add_samples([s.model_dump() for s in body.samples])
    return {"accepted": n}


@router.post("/ingest/status")
def ingest_status(body: StatusBody, authorization: str | None = Header(default=None)):
    _check_token(authorization)
    if body.state is None and body.connected is None:
        raise HTTPException(status_code=422, detail="state or connected required")
    state.set_status(body.state, body.device_name, body.rate_hz or 0.0,
                     time.time(), connected=body.connected)
    return {"ok": True}


@router.post("/live/hr")
def live_hr(body: HrBody):
    state.set_hr(body.bpm, body.source, time.time())
    return {"ok": True}


@router.get("/live/stream")
async def live_stream(request: Request):
    async def gen():
        since = state.current_seq()
        while not await request.is_disconnected():
            snap = state.snapshot(time.time(), since)
            since = state.current_seq()
            yield f"event: live\ndata: {json.dumps(snap)}\n\n"
            await asyncio.sleep(0.2)

    return StreamingResponse(
        gen(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
