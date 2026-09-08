import re
from typing import Any

from app.agents.base import BaseAgent
from app.domain.schemas.schemas import LeadScoringOutput

FUNDING_WORDS = re.compile(r"\b(fund(ing|ed)?|financ(ing|ed)|loan|capital|raised|investment)\b", re.IGNORECASE)
ENTERPRISE_SIZE = re.compile(r"\benterprise\b|\b[1-9]\d{0,2},\d{3}\b|\b[5-9]\d{2}\b|\b[1-9]\d{3,}\b", re.IGNORECASE)
CORE_INDUSTRIES = ("construction", "engineering", "enterprise")


class LeadScoringAgent(BaseAgent):
    """
    Rule-based ICP fit score, 0 to 100. The same data always gives the same score.

    Missing data earns no points and is listed as a gap. `confidence` is the share of the
    five factors that had data to work with, so a low score with low confidence means
    "we don't know yet" and not "bad fit".
    """

    def __init__(self):
        super().__init__(
            agent_id="lead_scoring_agent",
            name="Lead Scoring Agent",
            version="2.0.0",
            capabilities=["deterministic_scoring", "fit_classification", "explainable_ai"],
            supported_tasks=["score_lead"]
        )

    async def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        return score_account(
            payload.get("company_research") or {},
            payload.get("contact") or {},
            company_id=payload.get("company_id"),
        )


def score_account(
    company: dict[str, Any], contact: dict[str, Any], company_id: str | None = None
) -> dict[str, Any]:
    score = 0
    known_factors = 0
    positive: list[str] = []
    negative: list[str] = []

    # Factor 1: Active project (25), or a note about active work (15)
    projects = company.get("projects") or []
    if projects:
        known_factors += 1
        score += 25
        positive.append(f"Project on file: {projects[0].get('project_name')}")
    elif company.get("active_upcoming_work"):
        known_factors += 1
        score += 15
        positive.append(f"Active or upcoming work noted: {company['active_upcoming_work']}")
    else:
        negative.append("No projects on file")

    # Factor 2: Why-now signal (max 20)
    signals = company.get("signals") or []
    why_now = company.get("why_now_signal") or next((s.get("summary") for s in signals if s.get("summary")), None)
    if why_now:
        known_factors += 1
        funded = FUNDING_WORDS.search(why_now) or any(s.get("signal_type") == "FUNDING" for s in signals)
        score += 20 if funded else 12
        positive.append(f"{'Funding' if funded else 'Why-now'} signal: {why_now}")
    else:
        negative.append("No why-now signal on file")

    # Factor 3: Industry fit (max 25)
    industry = company.get("industry")
    if industry:
        known_factors += 1
        core = any(word in industry.lower() for word in CORE_INDUSTRIES)
        score += 25 if core else 15
        positive.append(f"{'Core' if core else 'Adjacent'} industry: {industry}")
    else:
        negative.append("Industry is not on file")

    # Factor 4: Decision-maker seniority (max 15)
    seniority = contact.get("seniority")
    if seniority:
        known_factors += 1
        if seniority in ("C-Level", "VP"):
            score += 15
            positive.append(f"Senior decision-maker on file ({seniority})")
        elif seniority in ("Director", "Head"):
            score += 10
            positive.append(f"Mid-level decision-maker on file ({seniority})")
        else:
            score += 5
            negative.append(f"Best contact on file is not senior ({seniority})")
    else:
        negative.append("No contact with a known seniority")

    # Factor 5: Company size (max 15)
    size = company.get("size")
    if size:
        known_factors += 1
        if ENTERPRISE_SIZE.search(size):
            score += 15
            positive.append(f"Enterprise-scale company ({size})")
        else:
            score += 10
            positive.append(f"Company size: {size}")
    else:
        negative.append("Company size is not on file")

    classification = "HIGH" if score >= 75 else "MEDIUM" if score >= 50 else "LOW"
    reasoning = f"Scored {score}/100 ({classification}) from {known_factors} of 5 factors with data."
    if negative:
        reasoning += f" Gaps: {'; '.join(negative)}."

    return LeadScoringOutput(
        company_id=company_id,
        contact_id=contact.get("id"),
        fit_score=score,
        fit_classification=classification,
        reasoning_summary=reasoning,
        positive_signals=positive,
        negative_signals=negative,
        confidence=round(known_factors / 5, 2)
    ).model_dump()
