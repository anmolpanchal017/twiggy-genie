
from fastapi import APIRouter, HTTPException, Depends
from backend.app.core.rate_limit import eval_limit

from backend.app.core.config import get_settings

from backend.app.schemas.evaluation import (
    EvaluationRequest,
    EvaluationTokenResponse,
)

from backend.app.services import evaluation_service


router = APIRouter(
    prefix="/api/eval",
    tags=["Evaluation"],
)


@router.post(
    "/token",
    response_model=EvaluationTokenResponse,
    dependencies=[Depends(eval_limit)],
)
def generate_token(data: EvaluationRequest):

    if not get_settings().eval_enabled:
        raise HTTPException(
            status_code=404,
            detail="Evaluation endpoint is disabled.",
        )

    return evaluation_service.create_evaluation_token(data)
