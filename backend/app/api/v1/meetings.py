from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.meeting_intelligence.intelligence import meeting_intelligence_agent
from app.core.database import get_db
from app.core.security import UserContext, get_current_user
from app.domain.models.models import Company, Lead, Meeting
from app.workflows.pursuit import get_or_create_lead

router = APIRouter(prefix="/meetings", tags=["Meetings & Intelligence"])


@router.get("")
async def list_meetings(
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    result = await db.execute(select(Meeting).where(Meeting.tenant_id == user.tenant_id))
    meetings = result.scalars().all()
    out = []
    for m in meetings:
        res_lead = await db.execute(select(Lead).where(Lead.id == m.lead_id))
        lead = res_lead.scalars().first()
        comp_name = None
        if lead:
            res_c = await db.execute(select(Company).where(Company.id == lead.company_id))
            comp = res_c.scalars().first()
            if comp:
                comp_name = comp.name

        out.append({
            "id": m.id,
            "title": m.title,
            "company_name": comp_name,
            "status": m.status,
            "meeting_link": m.meeting_link,
            "meeting_date": m.meeting_date,
            "transcript_text": m.transcript_text,
            "transcript_analysis": m.transcript_analysis,
            "created_at": m.created_at.isoformat() if m.created_at else None
        })
    return out


class CreateMeetingRequest(BaseModel):
    title: str = Field(min_length=1)
    company_id: str | None = None
    lead_id: str | None = None
    meeting_link: str | None = None
    meeting_date: str | None = None


@router.post("")
async def create_human_meeting(
    payload: CreateMeetingRequest,
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    """Record a meeting a person has arranged for an account on file."""
    if payload.lead_id:
        lead = await db.get(Lead, payload.lead_id)
        if not lead or lead.tenant_id != user.tenant_id:
            raise HTTPException(status_code=404, detail="Lead not found")
    elif payload.company_id:
        company = await db.get(Company, payload.company_id)
        if not company or company.tenant_id != user.tenant_id:
            raise HTTPException(status_code=404, detail="Account not found")
        lead = await _account_lead(db, company)
    else:
        raise HTTPException(status_code=400, detail="Choose the account this meeting is with.")

    mtg = Meeting(
        tenant_id=user.tenant_id,
        lead_id=lead.id,
        title=payload.title,
        status="SCHEDULED",
        calendar_provider="HUMAN_CALENDAR",
        meeting_link=payload.meeting_link or None,
        meeting_date=payload.meeting_date or None
    )
    db.add(mtg)
    lead.meeting_status = "SCHEDULED"
    lead.meeting_link = mtg.meeting_link
    lead.meeting_date = mtg.meeting_date
    lead.pipeline_stage = "MEETING_SCHEDULED"

    await db.commit()
    await db.refresh(mtg)
    return mtg


async def _account_lead(db: AsyncSession, company: Company) -> Lead:
    """The account's most recently active lead, or a new unscored one."""
    result = await db.execute(
        select(Lead).where(Lead.company_id == company.id).order_by(Lead.updated_at.desc()).limit(1)
    )
    return result.scalars().first() or await get_or_create_lead(db, company, None)


class TranscriptRequest(BaseModel):
    transcript: str = ""
    meeting_id: str | None = None


@router.post("/transcript")
async def analyze_meeting_transcript(
    payload: TranscriptRequest,
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    """Analyze a transcript. It is saved only when a meeting is given."""
    transcript_text = payload.transcript.strip()
    if not transcript_text:
        raise HTTPException(status_code=400, detail="Transcript text is required for AI analysis.")

    mtg = lead = company = None
    if payload.meeting_id:
        mtg = await db.get(Meeting, payload.meeting_id)
        if not mtg or mtg.tenant_id != user.tenant_id:
            raise HTTPException(status_code=404, detail="Meeting not found")
        lead = await db.get(Lead, mtg.lead_id)
        company = await db.get(Company, lead.company_id) if lead else None

    analysis = await meeting_intelligence_agent.execute({
        "transcript": transcript_text,
        "company_name": company.name if company else None
    })

    if mtg:
        mtg.transcript_text = transcript_text
        mtg.transcript_analysis = analysis
        mtg.status = "ANALYZED"
    if lead:
        lead.transcript_text = transcript_text
        lead.transcript_analysis = analysis
        lead.meeting_status = "ANALYZED"
        lead.pipeline_stage = "TRANSCRIPT_ANALYZED"
    if company:
        company.pipeline_stage = "TRANSCRIPT_ANALYZED"
        if analysis.get("next_actions"):
            company.recommended_next_action = str(analysis["next_actions"][0])
    await db.commit()

    return {
        "status": "SUCCESS",
        "saved": mtg is not None,
        "meeting_id": mtg.id if mtg else None,
        "company_name": company.name if company else None,
        "analysis": analysis
    }


@router.post("/propose")
async def propose_meeting_slots(
    payload: dict[str, Any],
    user: UserContext = Depends(get_current_user)
):
    return {
        "status": "SUCCESS",
        "proposed_slots": payload.get("proposed_slots", []),
        "calendar_provider": "HUMAN_CALENDAR"
    }

