from fastapi import APIRouter

from backend.claude_client import generate_report
from backend.config import get_settings
from backend.schemas import Evidence, InsightResponse

router = APIRouter()


@router.post("/insights/generate", response_model=InsightResponse)
def insights_generate(evidence: Evidence) -> InsightResponse:
    return generate_report(evidence, get_settings())
