from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import UserContext, get_current_user
from app.domain.schemas.schemas import EvaluationRunResponse
from app.evaluation.evaluator import evaluation_engine

router = APIRouter(prefix="/eval", tags=["AI Quality & Evaluation"])


@router.post("/run", response_model=EvaluationRunResponse)
async def run_evaluation_suite(
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    return await evaluation_engine.run_evaluation_suite(db=db, tenant_id=user.tenant_id)
