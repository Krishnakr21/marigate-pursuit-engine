import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.models import (
    Approval,
    AuditLog,
    Company,
    Lead,
    Meeting,
    OutreachMessage,
)
from app.events.bus import global_event_bus
from app.events.schemas import DomainEvent
from app.integrations.calendar.provider import MockCalendarProvider
from app.integrations.email.provider import MockEmailProvider
from app.integrations.linkedin.provider import MockLinkedInProvider
from app.workflows.cadence import cadence_engine

logger = logging.getLogger(__name__)

APPROVAL_EXPIRY_HOURS = 48

# Links between records. A reviewer edits the message, not what the approval belongs to.
LINK_KEYS = ("outreach_message_id", "lead_id", "contact_id", "company_id", "step_index", "step_name")


def _is_stale(approval: Approval) -> bool:
    created = approval.created_at
    if created.tzinfo is None:  # SQLite drops the timezone; values are stored in UTC
        created = created.replace(tzinfo=timezone.utc)
    return created < datetime.now(timezone.utc) - timedelta(hours=APPROVAL_EXPIRY_HOURS)


class HITLApprovalEngine:
    """The only place an outbound action is dispatched, and only after a person approves it."""

    def __init__(self):
        self.linkedin_provider = MockLinkedInProvider()
        self.email_provider = MockEmailProvider()
        self.calendar_provider = MockCalendarProvider()

    async def _load_pending(self, db: AsyncSession, approval_id: str, tenant_id: str) -> Approval:
        """Load and lock an approval that is still open to a decision."""
        result = await db.execute(
            select(Approval)
            .where(Approval.id == approval_id, Approval.tenant_id == tenant_id)
            .with_for_update()
        )
        approval = result.scalars().first()
        if not approval:
            raise ValueError(f"Approval record {approval_id} not found.")
        await db.refresh(approval)

        if approval.status == "PENDING" and _is_stale(approval):
            await self._expire(db, approval)
            await db.commit()
        if approval.status != "PENDING":
            raise ValueError(f"Approval {approval_id} is already in final state: {approval.status}")
        return approval

    async def _linked_message(self, db: AsyncSession, approval: Approval) -> OutreachMessage | None:
        message_id = (approval.draft_payload or {}).get("outreach_message_id") or approval.entity_id
        message = await db.get(OutreachMessage, message_id)
        return message if message and message.tenant_id == approval.tenant_id else None

    async def _expire(self, db: AsyncSession, approval: Approval) -> None:
        approval.status = "EXPIRED"
        message = await self._linked_message(db, approval)
        if message:
            message.approval_status = "EXPIRED"
        await cadence_engine.on_approval_decided(db, approval)

    async def expire_stale(self, db: AsyncSession, tenant_id: str) -> None:
        """
        Expire approvals nobody reviewed in time. Runs when approvals or cadences are read, so
        no background job is needed.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(hours=APPROVAL_EXPIRY_HOURS)
        result = await db.execute(
            select(Approval).where(
                Approval.tenant_id == tenant_id,
                Approval.status == "PENDING",
                Approval.created_at < cutoff
            )
        )
        stale = result.scalars().all()
        for approval in stale:
            await self._expire(db, approval)
        if stale:
            await db.commit()

    async def _dispatch(self, approval: Approval) -> dict[str, Any]:
        payload = approval.draft_payload
        if approval.action_type == "SEND_LINKEDIN":
            return await self.linkedin_provider.send_message(payload.get("recipient_url"), payload.get("body_text", ""))

        if approval.action_type == "SEND_EMAIL":
            if not payload.get("to_email"):
                raise ValueError("This email has no recipient address. Add one to the draft before approving it.")
            return await self.email_provider.send_email(
                payload["to_email"], payload.get("subject") or "", payload.get("body_text", "")
            )

        if approval.action_type == "BOOK_MEETING":
            if not payload.get("selected_slot") or not payload.get("attendee_email"):
                raise ValueError("Choose a time and an attendee email before approving this meeting.")
            return await self.calendar_provider.create_meeting(
                title=payload.get("title", "Introduction"),
                selected_slot=payload["selected_slot"],
                attendee_email=payload["attendee_email"]
            )
        return {}

    async def approve(
        self,
        db: AsyncSession,
        approval_id: str,
        user_id: str,
        tenant_id: str,
        edited_payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        approval = await self._load_pending(db, approval_id, tenant_id)
        original = approval.draft_payload or {}

        audit_changes = None
        if edited_payload:
            links = {key: original[key] for key in LINK_KEYS if key in original}
            approval.draft_payload = {**original, **edited_payload, **links}
            audit_changes = {"previous_payload": original, "edited_payload": approval.draft_payload}

        try:
            execution_result = await self._dispatch(approval)
        except ValueError:
            await db.rollback()  # leave the draft pending and unedited
            raise

        approval.status = "APPROVED"
        approval.approved_by_user_id = user_id
        approval.approved_at = datetime.now(timezone.utc)
        approval.audit_changes = audit_changes

        message = await self._linked_message(db, approval)
        if message:
            message.approval_status = "APPROVED"
            message.sent_at = approval.approved_at
            message.provider_message_id = execution_result.get("provider_message_id")
            message.subject = approval.draft_payload.get("subject")
            message.body_text = approval.draft_payload.get("body_text", message.body_text)
            await self._record_contact_made(db, approval, message)

        await cadence_engine.on_approval_decided(db, approval)

        db.add(AuditLog(
            tenant_id=tenant_id,
            user_id=user_id,
            action=f"HITL_APPROVAL_{approval.action_type}",
            resource_type="Approval",
            resource_id=approval.id,
            details={
                "action_type": approval.action_type,
                "execution_result": execution_result,
                "audit_changes": audit_changes
            }
        ))
        await db.commit()

        await global_event_bus.publish(DomainEvent(
            event_type="outreach.approved",
            correlation_id=approval.id,
            tenant_id=tenant_id,
            actor=f"user_{user_id}",
            payload={"approval_id": approval.id, "execution_result": execution_result}
        ))

        return {
            "approval_id": approval.id,
            "status": "APPROVED",
            "approved_by": user_id,
            "approved_at": approval.approved_at.isoformat(),
            "execution_result": execution_result
        }

    async def _record_contact_made(self, db: AsyncSession, approval: Approval, message: OutreachMessage) -> None:
        """Move this message's own lead on and, outside a cadence, propose a first meeting."""
        lead = await db.get(Lead, message.lead_id)
        if not lead:
            return
        if lead.pipeline_stage in ("IDENTIFIED", "CONTACT_IDENTIFIED"):
            lead.pipeline_stage = "OUTREACH_SENT"
        if approval.entity_type != "OUTREACH":
            return  # a cadence has its own meeting step

        already_proposed = await db.execute(
            select(Meeting.id).where(Meeting.lead_id == lead.id, Meeting.status == "PROPOSED").limit(1)
        )
        if already_proposed.scalar():
            return
        company = await db.get(Company, lead.company_id)
        db.add(Meeting(
            tenant_id=lead.tenant_id,
            lead_id=lead.id,
            title=f"Introduction: {company.name}",
            description="Proposed after the outreach was approved. The slots are placeholders because no calendar is connected.",
            proposed_slots=await self.calendar_provider.get_availability(),
            status="PROPOSED",
            calendar_provider="MOCK_CALENDAR",
        ))

    async def reject(
        self,
        db: AsyncSession,
        approval_id: str,
        user_id: str,
        tenant_id: str,
        reason: str
    ) -> dict[str, Any]:
        approval = await self._load_pending(db, approval_id, tenant_id)

        approval.status = "REJECTED"
        approval.approved_by_user_id = user_id
        approval.rejection_reason = reason
        approval.approved_at = datetime.now(timezone.utc)

        message = await self._linked_message(db, approval)
        if message:
            message.approval_status = "REJECTED"
        await cadence_engine.on_approval_decided(db, approval)

        db.add(AuditLog(
            tenant_id=tenant_id,
            user_id=user_id,
            action="HITL_REJECTION",
            resource_type="Approval",
            resource_id=approval.id,
            details={"rejection_reason": reason}
        ))
        await db.commit()

        await global_event_bus.publish(DomainEvent(
            event_type="outreach.rejected",
            correlation_id=approval.id,
            tenant_id=tenant_id,
            actor=f"user_{user_id}",
            payload={"approval_id": approval.id, "reason": reason}
        ))

        return {
            "approval_id": approval.id,
            "status": "REJECTED",
            "reason": reason
        }


hitl_engine = HITLApprovalEngine()
