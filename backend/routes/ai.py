from fastapi import APIRouter

from backend import ai_proof
from backend.agent import make_client
from backend.config import get_settings

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status")
def ai_status(check: bool = False):
    """Proof for Qovery challenge 02: gateway host, model served, credits left (from the gateway headers)."""
    return ai_proof.status(get_settings(), make_client, check=check)
