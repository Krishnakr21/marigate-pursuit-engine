from typing import Any

from app.agents.base import BaseAgent
from app.agents.facts import empty_facts
from app.domain.schemas.schemas import ContactSchema, LeadDiscoveryOutput


class LeadDiscoveryAgent(BaseAgent):
    """
    Ranks the named people already on file for an account.

    No contact-data vendor is connected, so an account without contacts returns none.
    """

    def __init__(self):
        super().__init__(
            agent_id="lead_discovery_agent",
            name="Lead Discovery Agent",
            version="2.0.0",
            capabilities=["contact_ranking", "decision_maker_mapping"],
            supported_tasks=["discover_leads"]
        )

    async def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        facts = payload.get("facts") or empty_facts(payload.get("company_name") or "")
        output = LeadDiscoveryOutput(
            company_id=facts["company"].get("id") or payload.get("company_id"),
            company_name=facts["company"]["name"],
            discovered_contacts=[ContactSchema.model_validate(c) for c in facts["contacts"]]
        )
        return output.model_dump()
