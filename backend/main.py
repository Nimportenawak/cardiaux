from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.routes import health, insights, live

app = FastAPI(title="cardiaux", version="0.1.0")
app.include_router(health.router)
app.include_router(insights.router)
app.include_router(live.router)

_root = Path(__file__).resolve().parent.parent

# Router first so /live/stream and /live/hr win over the static mount.
_live_ui = _root / "live_ui"
if _live_ui.is_dir():
    app.mount("/live", StaticFiles(directory=_live_ui, html=True), name="live_ui")

_pitch = _root / "pitch"
if _pitch.is_dir():
    app.mount("/pitch", StaticFiles(directory=_pitch, html=True), name="pitch")
