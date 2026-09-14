from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.accounts import find_or_create_account
from app.approvals.engine import hitl_engine
from app.core.database import get_db
from app.core.security import UserContext, get_current_user
from app.domain.models.models import CadenceWorkflow
from app.workflows.cadence import cadence_engine

router = APIRouter(prefix="/workflows", tags=["Durable Workflows & Cadences"])


async def _owned_workflow(db: AsyncSession, workflow_id: str, user: UserContext) -> CadenceWorkflow:
    await hitl_engine.expire_stale(db, user.tenant_id)
    workflow = await db.get(CadenceWorkflow, workflow_id)
    if not workflow or workflow.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Cadence workflow not found")
    return workflow


class CreateCadenceRequest(BaseModel):
    company_id: str | None = None
    company_name: str | None = Field(None, max_length=255)
    title: str | None = None
    contact_id: str | None = None
    custom_steps: list[dict[str, Any]] | None = None


@router.post("/cadence", status_code=201)
async def create_cadence(
    payload: CreateCadenceRequest,
    db: AsyncSession = Depends(get_db),
    current_user: UserContext = Depends(get_current_user),
):
    """
    Creates a new multi-step, durable B2B sales pursuit cadence for a target company.

    An unknown company name is added as a new account.
    """
    company = await find_or_create_account(db, current_user, payload.company_id, payload.company_name)
    try:
        workflow = await cadence_engine.create_cadence(
            db=db,
            tenant_id=current_user.tenant_id,
            company_id=company.id,
            title=payload.title,
            contact_id=payload.contact_id,
            custom_steps=payload.custom_steps,
        )
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "id": workflow.id,
        "title": workflow.title,
        "company_id": workflow.company_id,
        "status": workflow.status,
        "total_steps": workflow.total_steps,
        "current_step_index": workflow.current_step_index,
        "next_run_at": workflow.next_run_at.isoformat() if workflow.next_run_at else None,
        "steps_config": workflow.steps_config,
    }


@router.get("/cadence")
async def list_cadences(
    status: str | None = Query(None, description="Filter by status (ACTIVE, PAUSED, COMPLETED, WAITING_APPROVAL)"),
    db: AsyncSession = Depends(get_db),
    current_user: UserContext = Depends(get_current_user),
):
    """
    List all sales pursuit cadences belonging to the active tenant.
    """
    await hitl_engine.expire_stale(db, current_user.tenant_id)
    items = await cadence_engine.list_cadences(db=db, tenant_id=current_user.tenant_id, status=status)
    return [
        {
            "id": w.id,
            "title": w.title,
            "company_id": w.company_id,
            "status": w.status,
            "current_step_index": w.current_step_index,
            "total_steps": w.total_steps,
            "next_run_at": w.next_run_at.isoformat() if w.next_run_at else None,
            "last_run_at": w.last_run_at.isoformat() if w.last_run_at else None,
            "created_at": w.created_at.isoformat(),
        }
        for w in items
    ]


@router.get("/cadence/{workflow_id}")
async def get_cadence(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: UserContext = Depends(get_current_user),
):
    """
    Retrieve full details, step configuration, and execution history for a cadence workflow.
    """
    workflow = await _owned_workflow(db, workflow_id, current_user)

    return {
        "id": workflow.id,
        "tenant_id": workflow.tenant_id,
        "company_id": workflow.company_id,
        "contact_id": workflow.contact_id,
        "title": workflow.title,
        "status": workflow.status,
        "current_step_index": workflow.current_step_index,
        "total_steps": workflow.total_steps,
        "steps_config": workflow.steps_config,
        "execution_history": workflow.execution_history,
        "next_run_at": workflow.next_run_at.isoformat() if workflow.next_run_at else None,
        "last_run_at": workflow.last_run_at.isoformat() if workflow.last_run_at else None,
        "created_at": workflow.created_at.isoformat(),
    }


@router.post("/cadence/{workflow_id}/step")
async def execute_cadence_step(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: UserContext = Depends(get_current_user),
):
    """
    Run the current step. Returns 400 while the cadence is waiting for approval.
    """
    await _owned_workflow(db, workflow_id, current_user)

    try:
        result = await cadence_engine.execute_step(
            db=db, workflow_id=workflow_id, user_id=current_user.user_id
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/cadence/{workflow_id}/pause")
async def pause_cadence(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: UserContext = Depends(get_current_user),
):
    """
    Pauses an active cadence workflow.
    """
    await _owned_workflow(db, workflow_id, current_user)

    try:
        updated = await cadence_engine.pause_cadence(db=db, workflow_id=workflow_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"id": updated.id, "status": updated.status}


@router.post("/cadence/{workflow_id}/resume")
async def resume_cadence(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: UserContext = Depends(get_current_user),
):
    """
    Resumes a paused cadence. It returns to WAITING_APPROVAL if its draft is still unreviewed.
    """
    await _owned_workflow(db, workflow_id, current_user)

    try:
        updated = await cadence_engine.resume_cadence(db=db, workflow_id=workflow_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"id": updated.id, "status": updated.status}
