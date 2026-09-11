import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.facts import load_account_facts
from app.agents.supervisor.supervisor import build_approval_request
from app.domain.models.models import Approval, CadenceWorkflow, Company, Meeting
from app.integrations.calendar.provider import MockCalendarProvider
from app.workflows.pursuit import get_or_create_lead, sender_name, store_draft, supervisor

logger = logging.getLogger(__name__)

CADENCE_ENTITY = "CADENCE_OUTREACH"


def _now() -> datetime:
    return datetime.now(timezone.utc)


DEFAULT_CADENCE_STEPS: list[dict[str, Any]] = [
    {
        "step_index": 0,
        "day_offset": 1,
        "name": "Day 1: Account Brief",
        "action_type": "RESEARCH_ACCOUNT",
        "channel": "SYSTEM",
        "description": "Build the account brief from the records on file and list what is missing.",
        "requires_hitl": False,
    },
    {
        "step_index": 1,
        "day_offset": 3,
        "name": "Day 3: Introduction Email (needs approval)",
        "action_type": "DRAFT_OUTREACH",
        "channel": "EMAIL",
        "description": "Draft an email to the best contact on file. It waits for approval before it is sent.",
        "requires_hitl": True,
    },
    {
        "step_index": 2,
        "day_offset": 6,
        "name": "Day 6: LinkedIn Follow-Up (needs approval)",
        "action_type": "DRAFT_OUTREACH",
        "channel": "LINKEDIN",
        "description": "Draft a short LinkedIn message. It waits for approval before it is sent.",
        "requires_hitl": True,
    },
    {
        "step_index": 3,
        "day_offset": 10,
        "name": "Day 10: Propose a Meeting",
        "action_type": "SCHEDULE_MEETING",
        "channel": "CALENDAR",
        "description": "Create a meeting proposal for the account owner to confirm.",
        "requires_hitl": False,
    },
]


def _needs_approval(step: dict[str, Any]) -> bool:
    """Anything that contacts a customer needs a person's approval, whatever the step config says."""
    action = str(step.get("action_type", "")).upper()
    return bool(step.get("requires_hitl")) or action == "DRAFT_OUTREACH" or action.startswith("SEND_")


class CadenceWorkflowEngine:
    """
    Multi-step sales cadence.

    A step that needs approval is not finished when its draft is written. The cadence stays on
    that step, in WAITING_APPROVAL, until a reviewer decides:

      approved            -> the cadence moves to the next step, or completes after the last one
      rejected or expired -> the cadence pauses on the same step; resuming writes a new draft

    Only `on_approval_decided` moves past the gate. Stepping, pausing and resuming cannot.
    """

    def __init__(self):
        self.research_agent = supervisor.research_agent
        self.outreach_agent = supervisor.outreach_agent
        self.calendar = MockCalendarProvider()

    async def _load(self, db: AsyncSession, workflow_id: str) -> CadenceWorkflow:
        # On Postgres the row lock stops two simultaneous requests from running a step twice.
        result = await db.execute(
            select(CadenceWorkflow).where(CadenceWorkflow.id == workflow_id).with_for_update()
        )
        workflow = result.scalars().first()
        if not workflow:
            raise ValueError(f"Workflow '{workflow_id}' not found")
        await db.refresh(workflow)
        return workflow

    async def _pending_approval(self, db: AsyncSession, workflow: CadenceWorkflow) -> Approval | None:
        result = await db.execute(
            select(Approval).where(
                Approval.entity_type == CADENCE_ENTITY,
                Approval.entity_id == workflow.id,
                Approval.status == "PENDING",
            )
        )
        return result.scalars().first()

    async def create_cadence(
        self,
        db: AsyncSession,
        tenant_id: str,
        company_id: str,
        title: str | None = None,
        contact_id: str | None = None,
        custom_steps: list[dict[str, Any]] | None = None,
    ) -> CadenceWorkflow:
        """Raises LookupError when the company or contact does not belong to this tenant."""
        company = await db.get(Company, company_id)
        if not company or company.tenant_id != tenant_id:
            raise LookupError("Account not found")
        if contact_id:
            facts = await load_account_facts(db, company)
            if contact_id not in {contact["id"] for contact in facts["contacts"]}:
                raise LookupError("Contact not found on this account")

        steps = DEFAULT_CADENCE_STEPS if custom_steps is None else custom_steps
        if not steps:
            raise ValueError("A cadence needs at least one step")
        steps = [{**step, "requires_hitl": _needs_approval(step)} for step in steps]

        workflow = CadenceWorkflow(
            id=f"cad_{uuid.uuid4().hex[:12]}",
            tenant_id=tenant_id,
            company_id=company_id,
            contact_id=contact_id,
            title=title or f"10-Day Multi-Touch Cadence for {company.name}",
            status="ACTIVE",
            current_step_index=0,
            total_steps=len(steps),
            steps_config=steps,
            execution_history=[],
            next_run_at=_now(),
            last_run_at=None,
            retry_count=0,
            max_retries=3,
        )
        db.add(workflow)
        await db.commit()
        await db.refresh(workflow)
        logger.info(f"Created cadence workflow '{workflow.id}' ({workflow.title}) for company {company_id}")
        return workflow

    async def execute_step(
        self, db: AsyncSession, workflow_id: str, user_id: str | None = None
    ) -> dict[str, Any]:
        """Run the current step. Raises ValueError when the cadence is not free to move."""
        workflow = await self._load(db, workflow_id)

        if workflow.status == "WAITING_APPROVAL" or await self._pending_approval(db, workflow):
            raise ValueError("This step is waiting for approval. Approve or reject its draft before continuing.")
        if workflow.status != "ACTIVE":
            raise ValueError(f"Cannot execute workflow in status '{workflow.status}'")

        step = workflow.steps_config[workflow.current_step_index]
        action = str(step.get("action_type", "MANUAL_TASK")).upper()
        entry: dict[str, Any] = {
            "step_index": workflow.current_step_index,
            "step_name": step.get("name", f"Step {workflow.current_step_index + 1}"),
            "action_type": action,
            "channel": step.get("channel", "EMAIL"),
            "executed_at": _now().isoformat(),
            "status": "SUCCESS",
        }
        company = await db.get(Company, workflow.company_id)

        if _needs_approval(step):
            approval = await self._draft_for_approval(db, workflow, company, step, entry, user_id)
            entry.update(
                status="WAITING_APPROVAL",
                approval_id=approval.id,
                note=f"Draft to {approval.draft_payload['recipient_name']} is waiting for approval.",
            )
            workflow.status = "WAITING_APPROVAL"
            workflow.next_run_at = None
        else:
            if action == "RESEARCH_ACCOUNT":
                entry["note"] = await self._research(db, company)
            elif action == "SCHEDULE_MEETING":
                entry["note"] = await self._propose_meeting(db, workflow, company)
            else:
                entry["status"] = "MANUAL"
                entry["note"] = f"Nothing is automated for {action}. Recorded as a manual step."
            self._advance(workflow)

        workflow.execution_history = [*(workflow.execution_history or []), entry]
        workflow.last_run_at = _now()
        await db.commit()
        await db.refresh(workflow)

        return {
            "workflow_id": workflow.id,
            "executed_step": entry,
            "current_step_index": workflow.current_step_index,
            "total_steps": workflow.total_steps,
            "status": workflow.status,
            "next_run_at": workflow.next_run_at.isoformat() if workflow.next_run_at else None,
        }

    def _advance(self, workflow: CadenceWorkflow) -> None:
        """Move past the current step. A paused cadence stays paused unless it has just finished."""
        done = workflow.steps_config[workflow.current_step_index]
        workflow.current_step_index += 1
        if workflow.current_step_index >= workflow.total_steps:
            workflow.status = "COMPLETED"
            workflow.next_run_at = None
            return
        if workflow.status == "WAITING_APPROVAL":
            workflow.status = "ACTIVE"
        following = workflow.steps_config[workflow.current_step_index]
        gap = following.get("day_offset", 1) - done.get("day_offset", 0)
        workflow.next_run_at = _now() + timedelta(days=max(1, gap))

    async def _draft_for_approval(
        self,
        db: AsyncSession,
        workflow: CadenceWorkflow,
        company: Company,
        step: dict[str, Any],
        entry: dict[str, Any],
        user_id: str | None,
    ) -> Approval:
        facts = await load_account_facts(db, company)
        contacts = facts["contacts"]
        contact = next((c for c in contacts if c["id"] == workflow.contact_id), contacts[0] if contacts else None)
        if not contact:
            raise ValueError(f"No named contact is on file for {company.name}. Add one on the account page before running this step.")

        channel = str(step.get("channel", "")).upper()
        if channel not in ("EMAIL", "LINKEDIN"):
            channel = self.outreach_agent.pick_channel(contact)
        if channel == "EMAIL" and not contact.get("email"):
            channel = "LINKEDIN"
            entry["channel_note"] = "No email address is on file, so this was drafted for LinkedIn."
        entry["channel"] = channel

        draft = await self.outreach_agent.execute({
            "facts": facts,
            "contact": contact,
            "channel": channel,
            "sender_name": await sender_name(db, user_id),
            "tenant_id": workflow.tenant_id,
        })
        lead = await get_or_create_lead(db, company, contact["id"])
        return await store_draft(
            db, lead, draft,
            build_approval_request(facts["company"], contact, draft, requested_by="cadence_orchestrator"),
            entity_type=CADENCE_ENTITY,
            entity_id=workflow.id,
            extra_payload={"step_index": workflow.current_step_index, "step_name": entry["step_name"]},
        )

    async def _research(self, db: AsyncSession, company: Company) -> str:
        research = await self.research_agent.execute({
            "facts": await load_account_facts(db, company), "tenant_id": company.tenant_id
        })
        company.research_summary = research["research_summary"]
        company.research_confidence = research["confidence"]
        if company.pipeline_stage in ("IDENTIFIED", "TARGET"):
            company.pipeline_stage = "RESEARCHED"
        gaps = ", ".join(research["missing_fields"])
        return f"Account brief updated.{f' Still missing: {gaps}.' if gaps else ''}"

    async def _propose_meeting(self, db: AsyncSession, workflow: CadenceWorkflow, company: Company) -> str:
        contacts = (await load_account_facts(db, company))["contacts"]
        contact_id = workflow.contact_id or (contacts[0]["id"] if contacts else None)
        lead = await get_or_create_lead(db, company, contact_id)
        db.add(Meeting(
            tenant_id=workflow.tenant_id,
            lead_id=lead.id,
            title=f"Introduction: {company.name}",
            description="Proposed by the cadence. The slots are placeholders because no calendar is connected.",
            proposed_slots=await self.calendar.get_availability(),
            status="PROPOSED",
        ))
        return "Meeting proposed. No calendar is connected, so confirm a time yourself."

    async def on_approval_decided(self, db: AsyncSession, approval: Approval) -> None:
        """Apply a reviewer's decision, or an expiry, to the cadence. The caller commits."""
        if approval.entity_type != CADENCE_ENTITY:
            return
        workflow = await self._load(db, approval.entity_id)
        workflow.execution_history = [
            {**entry, "status": approval.status, "note": self._decision_note(approval)}
            if entry.get("approval_id") == approval.id else entry
            for entry in workflow.execution_history or []
        ]
        if approval.status == "APPROVED":
            if approval.draft_payload.get("step_index") == workflow.current_step_index:
                self._advance(workflow)
        elif workflow.status == "WAITING_APPROVAL":
            workflow.status = "PAUSED"

    @staticmethod
    def _decision_note(approval: Approval) -> str:
        if approval.status == "APPROVED":
            return "Approved by a reviewer."
        if approval.status == "EXPIRED":
            return "Nobody reviewed the draft in time. Resume to write a new one."
        return f"Rejected: {approval.rejection_reason}. Resume to write a new draft."

    async def pause_cadence(self, db: AsyncSession, workflow_id: str) -> CadenceWorkflow:
        workflow = await self._load(db, workflow_id)
        if workflow.status not in ("ACTIVE", "WAITING_APPROVAL"):
            raise ValueError(f"Cannot pause a cadence in status '{workflow.status}'")
        workflow.status = "PAUSED"
        await db.commit()
        await db.refresh(workflow)
        return workflow

    async def resume_cadence(self, db: AsyncSession, workflow_id: str) -> CadenceWorkflow:
        """Go back to work. A draft still waiting for review keeps the cadence at the gate."""
        workflow = await self._load(db, workflow_id)
        if workflow.status != "PAUSED":
            raise ValueError(f"Cannot resume a cadence in status '{workflow.status}'")
        if await self._pending_approval(db, workflow):
            workflow.status = "WAITING_APPROVAL"
        else:
            workflow.status = "ACTIVE"
            workflow.next_run_at = _now()
        await db.commit()
        await db.refresh(workflow)
        return workflow

    async def list_cadences(
        self,
        db: AsyncSession,
        tenant_id: str,
        status: str | None = None,
    ) -> list[CadenceWorkflow]:
        query = select(CadenceWorkflow).where(CadenceWorkflow.tenant_id == tenant_id)
        if status:
            query = query.where(CadenceWorkflow.status == status)
        query = query.order_by(CadenceWorkflow.created_at.desc())
        res = await db.execute(query)
        return list(res.scalars().all())


cadence_engine = CadenceWorkflowEngine()
