from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.approvals.engine import hitl_engine
from app.core.database import get_db
from app.core.rbac import require_reviewer
from app.core.security import UserContext, get_current_user
from app.domain.models.models import Approval
from app.domain.schemas.schemas import ApprovalActionRequest, ApprovalResponse

router = APIRouter(prefix="/approvals", tags=["HITL Approvals"])

@router.get("", response_model=list[ApprovalResponse])
async def list_approvals(
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    await hitl_engine.expire_stale(db, user.tenant_id)

    query = select(Approval).where(Approval.tenant_id == user.tenant_id)
    if status:
        query = query.where(Approval.status == status.upper())
    query = query.order_by(Approval.created_at.desc())

    result = await db.execute(query)
    return result.scalars().all()


@router.post("/{approval_id}/approve")
async def approve_action(
    approval_id: str,
    body: ApprovalActionRequest | None = None,
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(require_reviewer)
):
    try:
        edited_payload = body.edited_payload if body else None
        res = await hitl_engine.approve(
            db=db,
            approval_id=approval_id,
            user_id=user.user_id,
            tenant_id=user.tenant_id,
            edited_payload=edited_payload
        )
        return res
    except ValueError as val_err:
        raise HTTPException(status_code=400, detail=str(val_err))


@router.post("/{approval_id}/reject")
async def reject_action(
    approval_id: str,
    body: ApprovalActionRequest,
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(require_reviewer)
):
    reason = body.rejection_reason or "Rejected by human reviewer"
    try:
        res = await hitl_engine.reject(
            db=db,
            approval_id=approval_id,
            user_id=user.user_id,
            tenant_id=user.tenant_id,
            reason=reason
        )
        return res
    except ValueError as val_err:
        raise HTTPException(status_code=400, detail=str(val_err))
