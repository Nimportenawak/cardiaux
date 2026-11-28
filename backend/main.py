from fastapi import FastAPI

from backend.routes import health, insights

app = FastAPI(title="cardiaux", version="0.1.0")
app.include_router(health.router)
app.include_router(insights.router)
