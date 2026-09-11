import logging
import uuid
from typing import Any

from app.agents.base import BaseAgent
from app.agents.company_research import CompanyResearchAgent
from app.agents.crm import CRMPipelineAgent
from app.agents.facts import empty_facts
from app.agents.followup import FollowupAgent
from app.agents.lead_discovery import LeadDiscoveryAgent
from app.agents.lead_scoring import LeadScoringAgent
from app.agents.meeting_scheduler import MeetingSchedulerAgent
from app.agents.outreach import OutreachAgent
from app.agents.planner import PlannerAgent
from app.core.config import settings
from app.events.bus import global_event_bus
from app.events.schemas import DomainEvent

logger = logging.getLogger(__name__)

TOTAL_STEPS = 6  # the sixth is the approval gate, reported once the approval is stored


class SupervisorAgent(BaseAgent):
    """
    Supervisor Agent orchestrates multi-agent goal execution, state tracking,
    event bus publishing, retry logic, and strict HITL Approval policy enforcement.
    """
    def __init__(self):
        super().__init__(
            agent_id="supervisor_agent",
            name="Supervisor Agent",
            version="1.0.0",
            capabilities=["agent_orchestration", "policy_enforcement", "hitl_gatekeeper"],
            supported_tasks=["pursue_account", "orchestrate_goal"]
        )
        self.planner = PlannerAgent()
        self.research_agent = CompanyResearchAgent()
        self.discovery_agent = LeadDiscoveryAgent()
        self.scoring_agent = LeadScoringAgent()
        self.outreach_agent = OutreachAgent()
        self.followup_agent = FollowupAgent()
        self.meeting_agent = MeetingSchedulerAgent()
        self.crm_agent = CRMPipelineAgent()

    async def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Run the pursuit pipeline over an account's facts.

        payload["on_step"], when given, is awaited with an event as each stage finishes. The
        live stream is built from these events, so it shows this run and not a recording.
        """
        facts = payload.get("facts") or empty_facts(payload.get("company_name") or "", payload.get("domain"))
        company_name = facts["company"]["name"]
        if not company_name:
            raise ValueError("A pursuit needs a company")
        tenant_id = payload.get("tenant_id", settings.DEFAULT_TENANT_ID)
        correlation_id = payload.get("correlation_id", f"corr_{uuid.uuid4().hex[:8]}")
        on_step = payload.get("on_step")

        async def report(step: int, phase: str, agent: BaseAgent, message: str, data: dict[str, Any]) -> None:
            if on_step:
                await on_step({
                    "step": step,
                    "total_steps": TOTAL_STEPS,
                    "phase": phase,
                    "agent_id": agent.agent_id,
                    "agent_name": agent.name,
                    "message": message,
                    "data": data,
                    "progress": round(step / TOTAL_STEPS * 100),
                })

        async def publish(event_type: str, actor: str, body: dict[str, Any]) -> None:
            await global_event_bus.publish(DomainEvent(
                event_type=event_type,
                correlation_id=correlation_id,
                tenant_id=tenant_id,
                actor=actor,
                payload=body
            ))

        logger.info(f"[SUPERVISOR] Initiating pursuit workflow for '{company_name}' (Correlation: {correlation_id})")

        # Step 1: Planning
        plan = await self.planner.execute({"goal": f"Pursue account {company_name}", "company_name": company_name})
        await report(1, "INIT", self, f"Planned the pursuit of {company_name}.", {"correlation_id": correlation_id})

        # Step 2: Company research
        await publish("company.research.requested", "supervisor_agent", {"company_name": company_name})
        research = await self.research_agent.execute({"facts": facts, "tenant_id": tenant_id})
        await publish("company.research.completed", "company_research_agent", research)
        await report(2, "RESEARCH", self.research_agent, research["research_summary"], {
            "projects": len(research["projects"]),
            "why_now_signal": research["why_now_signal"],
            "missing_fields": research["missing_fields"],
            "generated_by": research["generated_by"],
        })

        # Step 3: Contacts
        discovery = await self.discovery_agent.execute({"facts": facts})
        contacts = discovery["discovered_contacts"]
        contact = contacts[0] if contacts else None
        await report(
            3, "DISCOVERY", self.discovery_agent,
            f"Best contact on file: {contact['first_name']} {contact['last_name']}, {contact['title']}."
            if contact else f"No named contacts are on file for {company_name}.",
            {"contacts_on_file": len(contacts)},
        )

        # Step 4: Scoring
        scoring = await self.scoring_agent.execute({
            "company_id": facts["company"].get("id"),
            "company_research": research,
            "contact": contact or {}
        })
        await publish("lead.scoring.completed", "lead_scoring_agent", scoring)
        await report(4, "SCORING", self.scoring_agent, scoring["reasoning_summary"], {
            "fit_score": scoring["fit_score"],
            "fit_classification": scoring["fit_classification"],
            "confidence": scoring["confidence"],
        })

        result = {
            "correlation_id": correlation_id,
            "plan": plan,
            "research": research,
            "discovered_contacts": contacts,
            "scoring": scoring,
        }

        # Nobody to write to: stop here rather than address a message to an invented person.
        if not contact:
            message = f"No named contact is on file for {company_name}, so nothing was drafted. Add one on the account page, then run this again."
            await report(5, "SYNTHESIS", self.outreach_agent, message, {"drafted": False})
            return {
                **result, "status": "NEEDS_CONTACT", "message": message,
                "outreach_draft": None, "approval_required": None,
            }

        # Step 5: Outreach draft
        draft = await self.outreach_agent.execute({
            "facts": facts, "contact": contact, "sender_name": payload.get("sender_name"), "tenant_id": tenant_id
        })
        await report(5, "SYNTHESIS", self.outreach_agent, f"Drafted {'an email' if draft['channel'] == 'EMAIL' else 'a LinkedIn message'} to {contact['first_name']} {contact['last_name']}.", {
            "drafted": True,
            "channel": draft["channel"],
            "subject": draft["subject"],
            "body_text": draft["body_text"],
            "generated_by": draft["generated_by"],
            "warnings": draft["warnings"],
        })

        # The caller stores this as a pending approval. Nothing is sent from here.
        approval_req = build_approval_request(facts["company"], contact, draft, requested_by=self.agent_id)
        await publish("outreach.approval.requested", "supervisor_agent", approval_req)
        return {
            **result,
            "status": "APPROVAL_REQUIRED",
            "message": f"The draft to {contact['first_name']} {contact['last_name']} is waiting for approval.",
            "outreach_draft": draft,
            "approval_required": approval_req,
        }


def build_approval_request(
    company: dict[str, Any], contact: dict[str, Any], draft: dict[str, Any], requested_by: str
) -> dict[str, Any]:
    """Everything a reviewer needs to judge a draft: who it goes to, why, and any warnings."""
    return {
        "entity_type": "OUTREACH",
        "action_type": f"SEND_{draft['channel']}",
        "draft_payload": {
            **draft,
            "company_id": company.get("id"),
            "company_name": company.get("name"),
            "recipient_name": f"{contact['first_name']} {contact.get('last_name') or ''}".strip(),
            "recipient_title": contact.get("title"),
            "recipient_url": contact.get("linkedin_url"),
            "to_email": contact.get("email"),
        },
        # A draft that states something not on file needs a closer look.
        "risk_level": "HIGH" if draft.get("warnings") else "MEDIUM",
        "status": "PENDING",
        "requested_by_agent": requested_by,
    }
