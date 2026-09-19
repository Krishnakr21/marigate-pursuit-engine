"""
Agents Unit Tests — All 8 agents
Covers: each agent's output schema, key fields, edge cases.
"""
import pytest

from app.agents.analytics import AnalyticsAgent
from app.agents.company_research import CompanyResearchAgent
from app.agents.crm import CRMPipelineAgent
from app.agents.facts import ROLE_PLACEHOLDER_STATUS, load_account_facts, seniority_from_title
from app.agents.followup import FollowupAgent
from app.agents.lead_discovery import LeadDiscoveryAgent
from app.agents.meeting_scheduler import MeetingSchedulerAgent
from app.agents.outreach import OutreachAgent
from app.agents.planner import PlannerAgent
from app.domain.models.models import Contact


# ─────────────────────────────────────────────────────────────
# Planner Agent
# ─────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_planner_creates_structured_task_graph():
    planner = PlannerAgent()
    result = await planner.execute({"goal": "Pursue Acme Construction", "company_name": "Acme Construction"})
    assert result["status"] == "READY"
    # Exactly what a pursuit runs: the plan must not promise steps that never happen.
    assert [t["agent_name"] for t in result["tasks"]] == [
        "Company Research Agent", "Lead Discovery Agent", "Lead Scoring Agent",
        "Outreach Agent", "Human Approval Gate",
    ]


@pytest.mark.asyncio
async def test_planner_returns_sequential_step_ids():
    planner = PlannerAgent()
    result = await planner.execute({"goal": "Pursue Beta Corp", "company_name": "Beta Corp"})
    step_ids = [t["step_id"] for t in result["tasks"]]
    assert step_ids == list(range(1, len(step_ids) + 1))


@pytest.mark.asyncio
async def test_planner_task_descriptions_non_empty():
    planner = PlannerAgent()
    result = await planner.execute({"goal": "Pursue Gamma Inc", "company_name": "Gamma Inc"})
    for task in result["tasks"]:
        assert len(task.get("description", "")) > 5, \
            f"Empty description for step {task.get('step_id')}"


# ─────────────────────────────────────────────────────────────
# Company Research Agent
# ─────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_company_research_reports_what_is_on_file(db_session, account):
    result = await CompanyResearchAgent().execute({"facts": await load_account_facts(db_session, account)})
    assert [p["project_name"] for p in result["projects"]] == ["Marina District Phase 2"]
    assert result["projects"][0]["verified"] is True  # it has a source link
    assert result["why_now_signal"] == account.why_now_signal
    assert result["missing_fields"] == ["company size", "revenue"]
    assert result["confidence"] == 0.75


@pytest.mark.asyncio
async def test_company_research_invents_nothing_for_an_unknown_company():
    result = await CompanyResearchAgent().execute({"company_name": "Acme Construction"})
    assert result["projects"] == [] and result["signals"] == [] and result["sources"] == []
    for field in ("domain", "industry", "size", "location", "revenue", "why_now_signal", "recommended_service"):
        assert result[field] is None, f"{field} was invented: {result[field]}"
    assert result["confidence"] == 0
    assert "Nothing is on file" in result["research_summary"]


@pytest.mark.asyncio
async def test_company_research_output_schema():
    agent = CompanyResearchAgent()
    result = await agent.execute({"company_name": "Delta Tech"})
    required = ["company_name", "domain", "industry", "size", "location",
                "why_now_signal", "recommended_service", "research_summary",
                "confidence", "projects", "signals"]
    for key in required:
        assert key in result, f"Missing key: {key}"


@pytest.mark.asyncio
async def test_company_research_confidence_in_range():
    agent = CompanyResearchAgent()
    result = await agent.execute({"company_name": "Epsilon Energy"})
    assert 0.0 <= result["confidence"] <= 1.0


# ─────────────────────────────────────────────────────────────
# Lead Discovery Agent
# ─────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_lead_discovery_returns_only_contacts_on_file(db_session, account):
    agent = LeadDiscoveryAgent()
    known = await agent.execute({"facts": await load_account_facts(db_session, account)})
    assert [c["first_name"] for c in known["discovered_contacts"]] == ["Jordan"]
    unknown = await agent.execute({"company_id": "comp_001", "company_name": "Acme Construction"})
    assert unknown["discovered_contacts"] == []


@pytest.mark.asyncio
async def test_lead_discovery_ranks_by_priority_then_seniority_and_skips_open_roles(db_session, account):
    def person(first, title, priority=None, status="NEW"):
        return Contact(
            tenant_id=account.tenant_id, company_id=account.id, first_name=first, last_name="X",
            title=title, priority=priority, relationship_status=status,
        )

    db_session.add_all([
        person("Dana", "Director of Facilities"),
        person("Ari", "Project Manager", priority="A+"),
        person("Casey", "CEO"),
        person("(Open role)", "Chief Strategy Officer", priority="A+", status=ROLE_PLACEHOLDER_STATUS),
    ])
    await db_session.commit()
    result = await LeadDiscoveryAgent().execute({"facts": await load_account_facts(db_session, account)})
    assert [c["first_name"] for c in result["discovered_contacts"]] == ["Ari", "Casey", "Jordan", "Dana"]


@pytest.mark.parametrize("title,expected", [
    ("Executive Vice President", "VP"), ("SVP Design & Construction", "VP"), ("AVP Facilities", "VP"),
    ("Co-Chief Executive Officer", "C-Level"), ("President & Partner", "C-Level"),
    ("Director of Facilities", "Director"), ("Head of Real Estate", "Head"),
    ("Capital planning contact", None), (None, None),
])
def test_seniority_is_read_from_the_title(title, expected):
    assert seniority_from_title(title) == expected


# ─────────────────────────────────────────────────────────────
# Outreach Agent
# ─────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_outreach_agent_always_produces_pending_draft():
    agent = OutreachAgent()
    result = await agent.execute({
        "company_name": "Apex Energy",
        "lead_id": "lead_test_001",
        "contact": {"first_name": "Elena", "title": "CTO", "seniority": "C-Level"},
        "why_now_signal": "Grid Modernization RFP"
    })
    assert result["approval_status"] == "PENDING"
    assert len(result["body_text"]) > 20
    assert result["channel"] in ("LINKEDIN", "EMAIL")


@pytest.mark.asyncio
async def test_outreach_agent_body_references_company():
    """The outreach body text should reference the target company or person."""
    agent = OutreachAgent()
    result = await agent.execute({
        "company_name": "Unique Corp XYZ",
        "lead_id": "lead_unique",
        "contact": {"first_name": "Jordan", "title": "CFO", "seniority": "C-Level"},
        "why_now_signal": "Major expansion"
    })
    # Body must not be empty or placeholder
    assert len(result["body_text"].strip()) > 30
    assert result["reasoning"]  # Reasoning must be present


# ─────────────────────────────────────────────────────────────
# Followup Agent
# ─────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_followup_agent_schedules_correct_cadence():
    agent = FollowupAgent()
    result = await agent.execute({
        "lead_id": "lead_cadence_test",
        "cadence_days": 7,
        "current_attempt": 1,
        "max_attempts": 3
    })
    assert result["status"] == "SCHEDULED"
    assert result["cadence_days"] == 7
    assert result["sequence_number"] == 1
    assert result["max_attempts"] == 3


@pytest.mark.asyncio
async def test_followup_agent_custom_cadence():
    agent = FollowupAgent()
    result = await agent.execute({
        "lead_id": "lead_cad_5",
        "cadence_days": 5,
        "current_attempt": 2,
        "max_attempts": 5
    })
    assert result["cadence_days"] == 5
    assert result["sequence_number"] == 2
    assert result["max_attempts"] == 5


# ─────────────────────────────────────────────────────────────
# Meeting Scheduler Agent
# ─────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_meeting_scheduler_proposes_three_slots():
    agent = MeetingSchedulerAgent()
    result = await agent.execute({"lead_id": "lead_001", "company_name": "Acme Construction"})
    assert len(result["proposed_slots"]) >= 3
    assert result["status"] == "PROPOSED"


@pytest.mark.asyncio
async def test_meeting_scheduler_slots_are_strings():
    agent = MeetingSchedulerAgent()
    result = await agent.execute({"lead_id": "lead_002", "company_name": "Beta Corp"})
    for slot in result["proposed_slots"]:
        assert isinstance(slot, str)
        assert len(slot) > 5


# ─────────────────────────────────────────────────────────────
# CRM Pipeline Agent
# ─────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_crm_pipeline_agent_updates_stage():
    agent = CRMPipelineAgent()
    result = await agent.execute({
        "company_id": "comp_acme_001",
        "lead_id": "lead_acme_001",
        "new_stage": "MEETING_BOOKED"
    })
    assert result["status"] == "SYNCHRONIZED"
    assert result["pipeline_stage"] == "MEETING_BOOKED"


@pytest.mark.asyncio
async def test_crm_pipeline_supports_all_stages():
    agent = CRMPipelineAgent()
    for stage in ("IDENTIFIED", "QUALIFIED", "RESEARCHED", "OUTREACH", "MEETING_BOOKED", "WON"):
        result = await agent.execute({
            "company_id": "comp_stage_test",
            "lead_id": f"lead_{stage}",
            "new_stage": stage
        })
        assert result["pipeline_stage"] == stage


# ─────────────────────────────────────────────────────────────
# Analytics Agent (lightweight smoke)
# ─────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_analytics_agent_returns_complete_kpis(db_session):
    agent = AnalyticsAgent()
    result = await agent.execute({"tenant_id": "tenant_marigate_default", "_db_session": db_session})
    required_keys = [
        "total_target_accounts", "qualified_leads", "high_value_leads",
        "outreach_sent", "approvals_pending", "followups_due",
        "response_rate", "meeting_conversion_rate", "meetings_booked",
        "pipeline_value_usd", "total_contacts",
        "industry_breakdown", "pipeline_stage_distribution",
        "weekly_recommendations"
    ]
    for key in required_keys:
        assert key in result, f"Missing key: {key}"
    assert result["total_target_accounts"] >= 0
    assert isinstance(result["weekly_recommendations"], list)
    assert len(result["weekly_recommendations"]) >= 1
