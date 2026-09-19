import pytest

from app.domain.models.models import Approval, Meeting, OutreachMessage
from app.evaluation.evaluator import EvaluationEngine


@pytest.mark.asyncio
async def test_suite_passes_offline_and_says_what_it_could_not_measure():
    result = await EvaluationEngine().run_evaluation_suite()
    assert result["findings"] == []
    assert result["overall_system_rating"] == "CHECKS_PASSED"
    assert (result["lead_quality_score"], result["hallucination_rate"]) == (100.0, 0.0)
    assert (result["cases_run"], result["drafts_checked"]) == (3, 2)
    # No workspace records were given, so these are unknown and not a made-up number.
    assert result["approval_rate"] is None and result["meeting_conversion"] is None


@pytest.mark.asyncio
async def test_suite_catches_an_agent_that_makes_things_up():
    engine = EvaluationEngine()
    honest = engine.research_agent.run

    async def inventive(payload):
        output = await honest(payload)
        output["revenue"] = "$250M"
        output["research_summary"] += " They raised $85M in Series C."
        output["projects"].append({"project_name": "Regional Data Center Alpha"})
        return output

    engine.research_agent.run = inventive
    result = await engine.run_evaluation_suite()
    assert result["hallucination_rate"] == 60.0  # 3 of 5 texts
    assert result["research_factuality_score"] < 80
    assert result["overall_system_rating"] == "NEEDS_REFINEMENT"
    assert any("Regional Data Center Alpha" in finding for finding in result["findings"])


@pytest.mark.asyncio
async def test_suite_catches_a_poor_draft():
    engine = EvaluationEngine()

    async def careless(payload):
        return {"channel": "EMAIL", "subject": "Hi", "body_text": "Hi [Name], buy now.", "approval_status": "PENDING"}

    engine.outreach_agent.run = careless
    result = await engine.run_evaluation_suite()
    assert result["outreach_quality_score"] < 50
    assert any("greets the contact by name" in finding for finding in result["findings"])


@pytest.mark.asyncio
async def test_workspace_rates_come_from_the_database(client, db_session, account, auth_headers):
    def approval(status):
        return Approval(
            tenant_id=account.tenant_id, entity_type="OUTREACH", entity_id="x", action_type="SEND_EMAIL",
            draft_payload={}, status=status, requested_by_agent="test",
        )

    db_session.add_all([approval(s) for s in ("APPROVED", "APPROVED", "APPROVED", "REJECTED", "PENDING")])
    db_session.add_all([
        OutreachMessage(
            tenant_id=account.tenant_id, lead_id="l", channel="EMAIL", body_text="x", approval_status="APPROVED"
        ) for _ in range(4)
    ])
    db_session.add_all([
        Meeting(tenant_id=account.tenant_id, lead_id="l", title="Held", status="SCHEDULED"),
        Meeting(tenant_id=account.tenant_id, lead_id="l", title="Only proposed", status="PROPOSED"),
    ])
    await db_session.commit()
    body = (await client.post("/api/v1/eval/run", headers=auth_headers)).json()
    assert (body["approval_rate"], body["approvals_decided"], body["meeting_conversion"]) == (75.0, 4, 25.0)
    assert body["agent_latency_ms"] > 0
