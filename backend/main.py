from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.routes import health, insights

app = FastAPI(title="cardiaux", version="0.1.0")
app.include_router(health.router)
app.include_router(insights.router)

_pitch = Path(__file__).resolve().parent.parent / "pitch"
if _pitch.is_dir():
    app.mount("/pitch", StaticFiles(directory=_pitch, html=True), name="pitch")
