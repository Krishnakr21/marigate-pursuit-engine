"""
Test accounts for the evaluation suite. All companies and people here are made up.

Each case gives the agents a known set of facts, so the suite can check what comes back
against what went in. The three cases cover a rich, a partial and an empty record.
"""
from typing import Any

from app.agents.facts import empty_facts, seniority_from_title


def _case(case_id: str, expected_fit: str, company: dict[str, Any], projects=(), contact=None) -> dict[str, Any]:
    facts = empty_facts(company["name"])
    facts["company"].update(company)
    facts["projects"] = [dict(project) for project in projects]
    if contact:
        facts["contacts"] = [{**contact, "seniority": seniority_from_title(contact["title"])}]
    return {"test_case_id": case_id, "expected_fit_classification": expected_fit, "facts": facts}


EVALUATION_BENCHMARK_DATASET: list[dict[str, Any]] = [
    _case(
        "eval_001_complete_record", "HIGH",
        {
            "name": "Example Harbor Builders",
            "industry": "Construction & Engineering",
            "location": "Tampa, FL",
            "size": "1,000 - 5,000 employees",
            "why_now_signal": "Closed a $40M construction loan for the marina district",
            "lead_service": "Cost Management / Project Controls",
        },
        projects=[{
            "project_name": "Marina District Phase 2", "location": "Tampa, FL", "stage": "Preconstruction",
            "scale_context": "220 residences in two towers", "source_url": "https://example.com/marina-phase-2",
        }],
        contact={"first_name": "Jordan", "last_name": "Sample", "title": "Vice President, Construction"},
    ),
    _case(
        "eval_002_partial_record", "MEDIUM",
        {
            "name": "Example Valley Health",
            "industry": "Healthcare",
            "location": "Fresno, CA",
            "why_now_signal": "New outpatient building announced",
            "lead_service": "Program Controls",
        },
        projects=[{"project_name": "Outpatient Pavilion", "location": "Fresno, CA", "stage": "Planning"}],
        contact={"first_name": "Riley", "last_name": "Placeholder", "title": "Director of Facilities"},
    ),
    _case("eval_003_empty_record", "LOW", {"name": "Example Corner Hardware"}),
]
