import logging
import time
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.company_research import CompanyResearchAgent
from app.agents.facts import find_unsupported_claims
from app.agents.lead_scoring import LeadScoringAgent
from app.agents.outreach import OutreachAgent
from app.domain.models.models import Approval, Meeting, OutreachMessage
from app.evaluation.dataset import EVALUATION_BENCHMARK_DATASET
from app.integrations.llm.provider import llm_status

logger = logging.getLogger(__name__)

RESEARCH_FIELDS = ("industry", "size", "location", "revenue", "why_now_signal", "recommended_service")
MAX_WORDS = {"EMAIL": 150, "LINKEDIN": 120}


def _percent(part: int, whole: int) -> float | None:
    """None, not zero, when there was nothing to measure."""
    return round(part / whole * 100, 1) if whole else None


class EvaluationEngine:
    """
    Runs the agents on test accounts with known facts and measures what comes back.

    - lead quality: share of cases given the expected fit class
    - factuality: share of facts in the research output that match the input
    - hallucination rate: share of written texts with a figure or funding claim not in the input
    - outreach quality: share of basic writing checks the drafts pass
    - approval rate and meeting conversion: from this workspace's own records
    """

    def __init__(self):
        self.research_agent = CompanyResearchAgent()
        self.scoring_agent = LeadScoringAgent()
        self.outreach_agent = OutreachAgent()

    async def run_evaluation_suite(
        self, db: AsyncSession | None = None, tenant_id: str | None = None
    ) -> dict[str, Any]:
        findings: list[str] = []
        fit_matches = claims = true_claims = texts = unsupported_texts = checks = checks_passed = drafts = 0
        latencies: list[float] = []

        async def timed(agent, payload: dict[str, Any]) -> dict[str, Any]:
            start = time.perf_counter()
            output = await agent.execute({**payload, "tenant_id": tenant_id})
            latencies.append((time.perf_counter() - start) * 1000)
            return output

        for case in EVALUATION_BENCHMARK_DATASET:
            case_id, facts = case["test_case_id"], case["facts"]
            contact = facts["contacts"][0] if facts["contacts"] else None

            research = await timed(self.research_agent, {"facts": facts})
            for label, is_true in self._check_facts(research, facts):
                claims += 1
                true_claims += is_true
                if not is_true:
                    findings.append(f"{case_id}: research states {label}, which is not in the record")

            scoring = await timed(self.scoring_agent, {"company_research": research, "contact": contact or {}})
            if scoring["fit_classification"] == case["expected_fit_classification"]:
                fit_matches += 1
            else:
                findings.append(
                    f"{case_id}: scored {scoring['fit_classification']}, expected {case['expected_fit_classification']}"
                )

            written = [("research summary", research["research_summary"])]
            if contact:
                draft = await timed(self.outreach_agent, {"facts": facts, "contact": contact, "sender_name": "Sam Example"})
                drafts += 1
                written.append(("outreach draft", f"{draft['subject']}\n{draft['body_text']}"))
                for check, passed in self._check_draft(draft, facts["company"]["name"], contact).items():
                    checks += 1
                    checks_passed += passed
                    if not passed:
                        findings.append(f"{case_id}: outreach draft fails '{check}'")

            for label, text in written:
                texts += 1
                unsupported = find_unsupported_claims(text, facts)
                if unsupported:
                    unsupported_texts += 1
                    findings.append(f"{case_id}: {label} states {', '.join(unsupported)}, not in the record")

        approval_rate, decided, meeting_conversion = await self._workspace_rates(db, tenant_id)
        lead_quality = _percent(fit_matches, len(EVALUATION_BENCHMARK_DATASET))
        factuality = _percent(true_claims, claims)
        hallucination = _percent(unsupported_texts, texts)
        outreach_quality = _percent(checks_passed, checks)
        passed = (
            lead_quality == 100
            and (factuality is None or factuality >= 95)
            and hallucination == 0
            and (outreach_quality is None or outreach_quality >= 80)
        )
        result = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "cases_run": len(EVALUATION_BENCHMARK_DATASET),
            "drafts_checked": drafts,
            "ai_mode": llm_status()["mode"],
            "lead_quality_score": lead_quality,
            "research_factuality_score": factuality,
            "hallucination_rate": hallucination,
            "outreach_quality_score": outreach_quality,
            "approval_rate": approval_rate,
            "approvals_decided": decided,
            "meeting_conversion": meeting_conversion,
            "agent_latency_ms": round(sum(latencies) / len(latencies), 2),
            "overall_system_rating": "CHECKS_PASSED" if passed else "NEEDS_REFINEMENT",
            "findings": findings,
        }
        logger.info(f"[EVALUATION SUITE COMPLETE] {result['overall_system_rating']}, {len(findings)} finding(s)")
        return result

    @staticmethod
    def _check_facts(research: dict[str, Any], facts: dict[str, Any]) -> list[tuple[str, bool]]:
        """Compare each field and project the research returned with the record it was given."""
        company = facts["company"]
        known = {**company, "recommended_service": company.get("lead_service") or company.get("recommended_service")}
        results = [
            (f"{field} '{research[field]}'", research[field] == known.get(field))
            for field in RESEARCH_FIELDS if research.get(field)
        ]
        project_names = {project["project_name"] for project in facts["projects"]}
        results += [
            (f"project '{project['project_name']}'", project["project_name"] in project_names)
            for project in research["projects"]
        ]
        return results

    @staticmethod
    def _check_draft(draft: dict[str, Any], company_name: str, contact: dict[str, Any]) -> dict[str, bool]:
        body = draft["body_text"]
        return {
            "greets the contact by name": contact["first_name"] in body[:60],
            "names the company": company_name.lower() in body.lower(),
            "asks a question": "?" in body,
            "is short enough": len(body.split()) <= MAX_WORDS.get(draft["channel"], 150),
            "has no unfilled placeholder": "[" not in body and "{" not in body,
            "is held for approval": draft["approval_status"] == "PENDING",
        }

    @staticmethod
    async def _workspace_rates(
        db: AsyncSession | None, tenant_id: str | None
    ) -> tuple[float | None, int, float | None]:
        if db is None or tenant_id is None:
            return None, 0, None

        async def count(model, *conditions) -> int:
            query = select(func.count(model.id)).where(model.tenant_id == tenant_id, *conditions)
            return (await db.execute(query)).scalar() or 0

        approved = await count(Approval, Approval.status == "APPROVED")
        decided = approved + await count(Approval, Approval.status == "REJECTED")
        sent = await count(OutreachMessage, OutreachMessage.approval_status == "APPROVED")
        held = await count(Meeting, Meeting.status.in_(("BOOKED", "SCHEDULED", "ANALYZED")))
        return _percent(approved, decided), decided, _percent(min(held, sent), sent)


evaluation_engine = EvaluationEngine()
