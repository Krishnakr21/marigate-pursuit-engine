"""Runs a pursuit for one account and stores what it produced."""
import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.facts import load_account_facts
from app.agents.supervisor import SupervisorAgent
from app.agents.supervisor.supervisor import TOTAL_STEPS
from app.core.security import UserContext
from app.domain.models.models import Approval, AuditLog, Company, Lead, OutreachMessage, User

logger = logging.getLogger(__name__)
supervisor = SupervisorAgent()

# Running research again must not move an account backwards from these stages.
LATER_STAGES = {"HUMAN_REVIEW", "CONTACTED", "OUTREACH_SENT", "MEETING_SCHEDULED", "MEETING_BOOKED",
                "TRANSCRIPT_ANALYZED", "WON", "CLOSED"}

StepCallback = Callable[[dict[str, Any]], Awaitable[None]]


async def sender_name(db: AsyncSession, user_id: str | None) -> str | None:
    """The signed-in user's name for the signature, without a role suffix like "(Admin)"."""
    user = await db.get(User, user_id) if user_id else None
    return re.sub(r"\s*\([^)]*\)\s*$", "", user.full_name) if user else None


async def get_or_create_lead(db: AsyncSession, company: Company, contact_id: str | None) -> Lead:
    """One lead per contact. The contact-less lead made at import time is claimed by the first contact."""
    leads = (
        await db.execute(select(Lead).where(Lead.company_id == company.id).order_by(Lead.created_at, Lead.id))
    ).scalars().all()
    lead = next((item for item in leads if item.contact_id == contact_id), None)
    lead = lead or next((item for item in leads if item.contact_id is None), None)
    if not lead:
        lead = Lead(tenant_id=company.tenant_id, company_id=company.id, pipeline_stage="IDENTIFIED")
        db.add(lead)
    if contact_id:
        lead.contact_id = contact_id
    await db.flush()
    return lead


async def store_draft(
    db: AsyncSession,
    lead: Lead,
    draft: dict[str, Any],
    approval_request: dict[str, Any],
    entity_type: str = "OUTREACH",
    entity_id: str | None = None,
    extra_payload: dict[str, Any] | None = None,
) -> Approval:
    """Save a draft message and the approval that guards it, linked to each other."""
    message = OutreachMessage(
        tenant_id=lead.tenant_id,
        lead_id=lead.id,
        contact_id=draft.get("contact_id"),
        channel=draft["channel"],
        subject=draft.get("subject"),
        body_text=draft["body_text"],
        source_context=draft.get("source_context"),
        reasoning=draft.get("reasoning"),
        approval_status="PENDING",
    )
    db.add(message)
    await db.flush()

    approval = Approval(
        tenant_id=lead.tenant_id,
        entity_type=entity_type,
        entity_id=entity_id or message.id,
        action_type=approval_request["action_type"],
        draft_payload={
            **approval_request["draft_payload"],
            "lead_id": lead.id,
            "outreach_message_id": message.id,
            **(extra_payload or {}),
        },
        risk_level=approval_request["risk_level"],
        status="PENDING",
        requested_by_agent=approval_request["requested_by_agent"],
    )
    db.add(approval)
    await db.flush()
    return approval


async def _retire_pending_drafts(db: AsyncSession, lead: Lead) -> None:
    """A new draft replaces an unreviewed one, so the same person cannot be messaged twice."""
    pending = (
        await db.execute(
            select(OutreachMessage, Approval)
            .join(Approval, Approval.entity_id == OutreachMessage.id)
            .where(
                OutreachMessage.lead_id == lead.id,
                Approval.entity_type == "OUTREACH",
                Approval.status == "PENDING",
            )
        )
    ).all()
    for message, approval in pending:
        message.approval_status = "EXPIRED"
        approval.status = "EXPIRED"
        approval.rejection_reason = "Replaced by a newer draft"


async def run_pursuit(
    db: AsyncSession, company: Company, user: UserContext, on_step: StepCallback | None = None
) -> dict[str, Any]:
    facts = await load_account_facts(db, company)
    result = await supervisor.execute({
        "facts": facts,
        "company_name": company.name,
        "tenant_id": user.tenant_id,
        "sender_name": await sender_name(db, user.user_id),
        "on_step": on_step,
    })
    research, scoring, draft = result["research"], result["scoring"], result["outreach_draft"]

    company.research_summary = research["research_summary"]
    company.research_confidence = research["confidence"]
    if company.pipeline_stage not in LATER_STAGES:
        company.pipeline_stage = "RESEARCHED" if scoring["fit_classification"] == "LOW" else "QUALIFIED"

    lead = await get_or_create_lead(db, company, draft["contact_id"] if draft else None)
    lead.fit_score = scoring["fit_score"]
    lead.fit_classification = scoring["fit_classification"]
    lead.score_reasoning = scoring["reasoning_summary"]
    lead.positive_signals = scoring["positive_signals"]
    lead.negative_signals = scoring["negative_signals"]
    lead.score_confidence = scoring["confidence"]
    if draft and lead.pipeline_stage not in LATER_STAGES:
        lead.pipeline_stage = "CONTACT_IDENTIFIED"

    if draft:
        await _retire_pending_drafts(db, lead)
        approval = await store_draft(db, lead, draft, result["approval_required"])
        result["outreach_draft"] = {**draft, "lead_id": lead.id}
        result["approval_required"] = {
            **result["approval_required"],
            "id": approval.id,
            "entity_id": approval.entity_id,
            "draft_payload": approval.draft_payload,
        }

    db.add(AuditLog(
        tenant_id=user.tenant_id,
        user_id=user.user_id,
        action="PURSUIT_TRIGGERED",
        resource_type="Company",
        resource_id=company.id,
        details={
            "company_name": company.name,
            "correlation_id": result["correlation_id"],
            "outcome": result["status"],
        }
    ))
    await db.commit()
    result.update(company_id=company.id, lead_id=lead.id)

    if on_step:
        gate = result["approval_required"]
        await on_step({
            "step": TOTAL_STEPS,
            "total_steps": TOTAL_STEPS,
            "phase": "GOVERNANCE",
            "agent_id": supervisor.agent_id,
            "agent_name": "Human Approval Gate",
            "message": result["message"],
            "data": {
                "status": result["status"],
                "requires_review": bool(gate),
                "approval_id": gate["id"] if gate else None,
                "risk_level": gate["risk_level"] if gate else None,
                "company_id": company.id,
            },
            "progress": 100,
        })
    return result
