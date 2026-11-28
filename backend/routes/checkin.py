from fastapi import APIRouter, HTTPException

from backend import heart_score, scenarios

router = APIRouter()


@router.get("/scenarios")
def list_scenarios():
    return {"items": scenarios.SCENARIOS}


@router.get("/checkin")
def checkin(person: str = "U0117", date: str = "2025-10-22", scenario: str | None = None):
    if scenario:
        out = scenarios.build(scenario)
        if out is None:
            raise HTTPException(status_code=404, detail="Unknown scenario")
        return out
    return heart_score.compute(person, date)
