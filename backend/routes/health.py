from fastapi import APIRouter

from backend.config import APP_VERSION, get_settings
from backend.schemas import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    s = get_settings()
    return HealthResponse(
        status="ok",
        version=APP_VERSION,
        app_env=s.app_env,
        cloud_ai_configured=s.cloud_ai_configured,
    )
