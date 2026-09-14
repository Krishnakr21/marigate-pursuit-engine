from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.facts import load_account_facts
from app.api.v1.accounts import find_account
from app.core.database import get_db
from app.core.security import UserContext, get_current_user
from app.domain.models.models import OutreachMessage
from app.domain.schemas.schemas import OutreachResponse
from app.workflows.pursuit import sender_name, supervisor

router = APIRouter(prefix="/outreach", tags=["Outreach & Messages"])


@router.get("", response_model=list[OutreachResponse])
async def list_outreach_messages(
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    result = await db.execute(select(OutreachMessage).where(OutreachMessage.tenant_id == user.tenant_id))
    return result.scalars().all()


class OutreachDraftRequest(BaseModel):
    company_id: str | None = None
    company_name: str | None = None
    contact_id: str | None = None
    channel: Literal["EMAIL", "LINKEDIN"] | None = None


@router.post("/draft")
async def create_outreach_draft(
    payload: OutreachDraftRequest,
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    """Preview a draft for an account on file. Nothing is stored or queued for sending."""
    company = await find_account(db, user, payload.company_id, payload.company_name)
    if not company:
        raise HTTPException(status_code=404, detail="Account not found")
    facts = await load_account_facts(db, company)
    contacts = facts["contacts"]
    if payload.contact_id:
        contacts = [c for c in contacts if c["id"] == payload.contact_id]
    if not contacts:
        raise HTTPException(status_code=400, detail="No matching named contact is on file for this account")
    return await supervisor.outreach_agent.execute({
        "facts": facts,
        "contact": contacts[0],
        "channel": payload.channel,
        "sender_name": await sender_name(db, user.user_id),
        "tenant_id": user.tenant_id,
    })
