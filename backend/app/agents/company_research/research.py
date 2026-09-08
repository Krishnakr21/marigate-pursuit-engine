import json
import logging
from typing import Any

from app.agents.base import BaseAgent
from app.agents.facts import empty_facts, find_unsupported_claims, is_url
from app.domain.schemas.schemas import CompanyResearchOutput
from app.integrations.llm.provider import LLMUnavailable, get_llm_provider
from app.knowledge.rag_engine import knowledge_service

logger = logging.getLogger(__name__)


class CompanyResearchAgent(BaseAgent):
    """
    Builds an account brief from what the workspace has on file.

    It does not browse the web. Facts (projects, signals, sources, fields) always come from
    the account's own records. A language model, when connected, only writes the summary.
    """

    def __init__(self):
        super().__init__(
            agent_id="company_research_agent",
            name="Company Research Agent",
            version="2.0.0",
            capabilities=["account_brief", "project_summary", "data_gap_detection"],
            supported_tasks=["research_company"]
        )
        self.llm = get_llm_provider()

    async def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        facts = payload.get("facts") or empty_facts(payload.get("company_name") or "", payload.get("domain"))
        company, projects, contacts = facts["company"], facts["projects"], facts["contacts"]
        name = company["name"]
        service = company.get("lead_service") or company.get("recommended_service")

        # What a complete brief would need. The share present is the reported confidence.
        checklist = {
            "industry": company.get("industry"),
            "location": company.get("location"),
            "company size": company.get("size"),
            "revenue": company.get("revenue"),
            "why-now signal": company.get("why_now_signal"),
            "service to offer": service,
            "projects": projects or company.get("active_upcoming_work"),
            "named contacts": contacts,
        }
        missing = [label for label, value in checklist.items() if not value]

        summary, generated_by, warnings = self._summarise(company, projects, contacts, service), "offline", []
        if len(missing) < len(checklist):
            try:
                written = await self._write_summary(facts, payload.get("tenant_id"))
            except LLMUnavailable as exc:
                if self.llm.is_live:
                    logger.warning(f"[{self.name}] Using the offline summary: {exc}")
                    warnings.append(f"The language model was unavailable, so this summary is a template. ({exc})")
            else:
                unsupported = find_unsupported_claims(written, facts)
                if unsupported:
                    warnings.append(
                        "The model's summary was discarded because it stated figures that are not on file: "
                        + ", ".join(unsupported)
                    )
                else:
                    summary, generated_by = written, self.llm.name

        output = CompanyResearchOutput(
            company_name=name,
            domain=company.get("domain"),
            industry=company.get("industry"),
            size=company.get("size"),
            location=company.get("location"),
            revenue=company.get("revenue"),
            active_upcoming_work=company.get("active_upcoming_work"),
            why_now_signal=company.get("why_now_signal"),
            recommended_service=service,
            research_summary=summary,
            confidence=round(1 - len(missing) / len(checklist), 2),
            projects=[self._project(p) for p in projects],
            signals=self._signals(company),
            sources=self._sources(company, projects),
            missing_fields=missing,
            generated_by=generated_by,
            warnings=warnings,
        )
        return output.model_dump()

    async def _write_summary(self, facts: dict[str, Any], tenant_id: str | None) -> str:
        company = facts["company"]
        topics = [company.get("industry"), company.get("lead_service") or company.get("recommended_service")]
        topics += ["project"] if facts["projects"] else []
        advice, _ = knowledge_service.advice_for_prompt(" ".join(filter(None, topics)), tenant_id)
        prompt = (
            "Write a brief on this target account for a salesperson, in 2 to 4 plain sentences.\n"
            "Use only the facts below. Do not add figures, funding, projects, people or events that are not listed.\n"
            f"Facts: {json.dumps(facts, default=str)}\n"
            f"{advice}"
            'Return JSON: {"research_summary": "..."}'
        )
        reply = await self.llm.generate_json(prompt)
        summary = reply.get("research_summary") if isinstance(reply, dict) else None
        if not isinstance(summary, str) or not summary.strip():
            raise LLMUnavailable("The model returned no summary")
        return summary.strip()

    @staticmethod
    def _summarise(company: dict, projects: list, contacts: list, service: str | None) -> str:
        name = company["name"]
        parts = []
        about = " in ".join(filter(None, [company.get("industry"), company.get("location")]))
        if about:
            parts.append(f"{name}: {about}.")
        if projects:
            names = ", ".join(p["project_name"] for p in projects[:3])
            parts.append(f"Projects on file: {names}{', and others' if len(projects) > 3 else ''}.")
        elif company.get("active_upcoming_work"):
            parts.append(f"Active or upcoming work: {company['active_upcoming_work'].rstrip('.')}.")
        if company.get("why_now_signal"):
            parts.append(f"Why now: {company['why_now_signal'].rstrip('.')}.")
        if service:
            parts.append(f"Service to lead with: {service}.")
        if contacts:
            top = contacts[0]
            parts.append(f"Best contact on file: {top['first_name']} {top['last_name']}, {top['title']}.")
        if not parts:
            return f"Nothing is on file for {name} yet. Import a workbook that includes this account to build a brief."
        return " ".join(parts)

    @staticmethod
    def _project(project: dict) -> dict[str, Any]:
        source_url = project.get("source_url") or (project.get("source") if is_url(project.get("source")) else None)
        return {
            "id": project.get("id"),
            "project_name": project["project_name"],
            "project_type": project.get("project_type") or project.get("sector"),
            "budget": project.get("budget"),
            "timeframe": project.get("timeframe") or project.get("expected_completion"),
            "description": project.get("description") or project.get("scale_context"),
            "status": project.get("stage") or project.get("status"),
            "source_url": source_url,
            "verified": bool(source_url),  # there is a link a person can check
        }

    @staticmethod
    def _signals(company: dict) -> list[dict[str, Any]]:
        if not company.get("why_now_signal"):
            return []
        source = company.get("project_source") or company.get("company_source")
        return [{
            "signal_type": "WHY_NOW",
            "title": "Why now",
            "summary": company["why_now_signal"],
            "source_url": source if is_url(source) else None,
            "confidence": None,
        }]

    @staticmethod
    def _sources(company: dict, projects: list) -> list[dict[str, Any]]:
        found = [("Company source", company.get("company_source")), ("Project source", company.get("project_source"))]
        found += [(p["project_name"], p.get("source_url") or p.get("source")) for p in projects]
        unique: dict[str, str] = {}
        for title, url in found:
            if is_url(url):
                unique.setdefault(url.strip(), title)
        return [{"title": title, "url": url} for url, title in unique.items()]
