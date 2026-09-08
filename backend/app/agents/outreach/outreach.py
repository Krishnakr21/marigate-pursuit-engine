import json
import logging
import re
from typing import Any

from app.agents.base import BaseAgent
from app.agents.facts import find_unsupported_claims
from app.domain.schemas.schemas import OutreachDraftOutput
from app.integrations.llm.provider import LLMUnavailable, get_llm_provider
from app.knowledge.rag_engine import knowledge_service

logger = logging.getLogger(__name__)


class OutreachAgent(BaseAgent):
    """
    Drafts one message to one named contact. Every draft is PENDING until a person approves it.

    Order of preference: a language model working from the account's facts, then the intro
    already written for this contact in the workbook, then a short plain template.
    """

    def __init__(self):
        super().__init__(
            agent_id="outreach_agent",
            name="Outreach Agent",
            version="2.0.0",
            capabilities=["personalized_outreach_drafting", "multi_channel_messaging"],
            supported_tasks=["draft_outreach"]
        )
        self.llm = get_llm_provider()

    async def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        facts = payload.get("facts") or {}
        contact = payload.get("contact") or next(iter(facts.get("contacts") or []), None)
        company = facts.get("company") or {"name": payload.get("company_name")}
        if not contact or not contact.get("first_name"):
            raise ValueError("Outreach needs a named contact")
        if not company.get("name"):
            raise ValueError("Outreach needs a company")

        projects = facts.get("projects") or []
        channel = payload.get("channel") or self.pick_channel(contact)
        sender = payload.get("sender_name")

        subject, body, reasoning, generated_by = self._offline_draft(company, projects, contact, sender, channel)
        topics = ["outreach", channel, company.get("industry"), company.get("lead_service") or company.get("recommended_service")]
        advice, advice_titles = knowledge_service.advice_for_prompt(
            " ".join(filter(None, topics)), payload.get("tenant_id")
        )
        warnings: list[str] = []
        try:
            subject, body, reasoning = await self._write_draft(company, projects, contact, sender, channel, advice)
            generated_by = self.llm.name
        except LLMUnavailable as exc:
            if self.llm.is_live:
                logger.warning(f"[{self.name}] Using the offline draft: {exc}")
                warnings.append(f"The language model was unavailable, so this draft is a template. ({exc})")

        known = {"company": company, "projects": projects, "contact": contact, "sender": sender}
        unsupported = find_unsupported_claims(f"{subject}\n{body}", known)
        if unsupported:
            warnings.append("Check before sending, not found in the account data: " + ", ".join(unsupported))

        return OutreachDraftOutput(
            lead_id=payload.get("lead_id"),
            contact_id=contact.get("id"),
            channel=channel,
            subject=subject[:255],
            body_text=body,
            reasoning=reasoning,
            source_context={
                "project": projects[0]["project_name"] if projects else None,
                "why_now": company.get("why_now_signal"),
                "opening_context": contact.get("opening_context"),
                "why_this_person": contact.get("why_this_person"),
                # Only a model reads the notes. Templates and workbook intros do not.
                "playbook_notes": ", ".join(advice_titles) if generated_by == self.llm.name else None,
            },
            approval_status="PENDING",
            generated_by=generated_by,
            warnings=warnings,
        ).model_dump()

    @staticmethod
    def pick_channel(contact: dict[str, Any]) -> str:
        """Email only when there is an address to send to and the workbook does not prefer LinkedIn."""
        prefers_email = "email" in (contact.get("suggested_channel") or "").lower()
        if contact.get("email") and (prefers_email or not contact.get("linkedin_url")):
            return "EMAIL"
        return "LINKEDIN"

    async def _write_draft(self, company, projects, contact, sender, channel, advice) -> tuple[str, str, str]:
        # Internal notes guide the angle but must not be quoted to the prospect.
        internal = {
            "why_now": company.get("why_now_signal"),
            "opening_context": contact.get("opening_context"),
            "why_this_person": contact.get("why_this_person"),
        }
        public = {
            "company": company["name"],
            "industry": company.get("industry"),
            "projects": [
                {key: p.get(key) for key in ("project_name", "location", "stage", "sector")} for p in projects[:3]
            ],
            "service_we_offer": company.get("lead_service") or company.get("recommended_service"),
            "recipient": {"first_name": contact["first_name"], "title": contact.get("title")},
            "sender_name": sender,
        }
        prompt = (
            f"Draft one {channel} message from the sender to the recipient.\n"
            f"Facts you may state: {json.dumps(public, default=str)}\n"
            f"Internal notes, for choosing the angle only. Never quote or mention them: {json.dumps(internal, default=str)}\n"
            f"{advice}"
            f"Rules: address the recipient by first name; under {110 if channel == 'EMAIL' else 70} words; plain and "
            "respectful; one question at the end; no figures, results, customers or events that are not in the facts.\n"
            'Return JSON: {"subject": "...", "body_text": "...", "reasoning": "one sentence on the angle"}'
        )
        reply = await self.llm.generate_json(prompt)
        body = reply.get("body_text") if isinstance(reply, dict) else None
        if not isinstance(body, str) or not body.strip():
            raise LLMUnavailable("The model returned no message")
        subject, reasoning = reply.get("subject"), reply.get("reasoning")
        return (
            subject.strip() if isinstance(subject, str) and subject.strip() else self._subject(company, projects),
            body.strip(),
            reasoning.strip() if isinstance(reasoning, str) and reasoning.strip() else "Written from the account's data.",
        )

    @staticmethod
    def _subject(company, projects) -> str:
        return f"Introduction: {projects[0]['project_name'] if projects else company['name']}"

    def _offline_draft(self, company, projects, contact, sender, channel) -> tuple[str, str, str, str]:
        subject = self._subject(company, projects)
        intro = (contact.get("linkedin_intro") or "").strip()
        if intro and channel == "LINKEDIN":
            return subject, intro, "Uses the intro written for this contact in the imported workbook.", "workbook"

        if projects:
            place = projects[0].get("location")
            topic = f"{projects[0]['project_name']}{f' in {place}' if place else ''}"
            opening = f"I'm getting in touch about {company['name']}'s project {topic}."
        else:
            opening = f"I'm getting in touch about upcoming work at {company['name']}."

        service = company.get("lead_service") or company.get("recommended_service")
        offer = ""
        if service:
            items = [item.strip() for item in re.split(r"[/;]", service) if item.strip()]
            listed = " and ".join(filter(None, [", ".join(items[:-1]), items[-1]]))
            offer = f" We help owners with {listed}."

        body = (
            f"Hi {contact['first_name']},\n\n"
            f"{opening}{offer}\n\n"
            "Would you be open to a 15-minute call to see whether we could be useful to you?\n\n"
            f"Best regards,\n{sender or '[Your name]'}"
        )
        used = "project on file" if projects else "company name"
        return subject, body, f"Template filled in with the {used} and the service to lead with.", "template"
