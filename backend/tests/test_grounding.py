"""Agents report what is on file. Whatever a model adds is dropped or flagged."""
import pytest

from app.agents.company_research import CompanyResearchAgent
from app.agents.facts import empty_facts, find_unsupported_claims, load_account_facts
from app.agents.meeting_intelligence.intelligence import NOT_STATED, MeetingIntelligenceAgent
from app.agents.outreach import OutreachAgent
from app.integrations.llm.provider import BaseLLMProvider, LLMUnavailable


class FakeModel(BaseLLMProvider):
    name, model, is_live = "fake", "fake-1", True

    def __init__(self, reply):
        self.reply, self.prompts = reply, []

    async def generate_json(self, prompt, schema=None):
        self.prompts.append(prompt)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def _with(agent, reply):
    agent.llm = FakeModel(reply)
    return agent


CONTACT = {"id": "c1", "first_name": "Jordan", "last_name": "Sample", "title": "VP Construction"}


def _facts(name: str, project: str, service: str = "Estimating") -> dict:
    facts = empty_facts(name)
    facts["company"].update(lead_service=service, why_now_signal="Internal: met their CFO twice, budget is tight")
    facts["projects"] = [{"project_name": project, "location": "Tampa, FL"}]
    facts["contacts"] = [CONTACT]
    return facts


@pytest.mark.parametrize("text,unsupported", [
    ("Congratulations on the $85M Series C.", ["$85M", "Series C"]),
    ("We cut cycle time by 40%.", ["40%"]),
    ("Your $40M loan for 3 projects", []),
    ("Could we talk for 15 minutes?", []),
    ("A 20-minute call about Phase 2", []),
    ("No figures here.", []),
])
def test_unsupported_claims(text, unsupported):
    facts = {"company": {"why_now_signal": "Closed a $40M loan"}, "projects": [{"project_name": "Phase 2"}, {}, {}]}
    assert find_unsupported_claims(text, facts) == unsupported


@pytest.mark.asyncio
async def test_different_companies_get_different_output():
    """The original gave every company the same research and the same "Hi Marcus" message."""
    outputs = []
    for facts in (_facts("Harbor Builders", "Marina Phase 2"), _facts("Valley Health", "Outpatient Pavilion")):
        research = await CompanyResearchAgent().execute({"facts": facts})
        draft = await OutreachAgent().execute({"facts": facts, "sender_name": "Sam Example"})
        assert facts["company"]["name"] in draft["body_text"] and facts["projects"][0]["project_name"] in draft["body_text"]
        assert draft["body_text"].endswith("Sam Example")
        outputs.append((research["research_summary"], draft["body_text"]))
    assert outputs[0][0] != outputs[1][0] and outputs[0][1] != outputs[1][1]


@pytest.mark.asyncio
async def test_offline_draft_keeps_internal_notes_out_of_the_message():
    draft = await OutreachAgent().execute({"facts": _facts("Harbor Builders", "Marina Phase 2")})
    assert "CFO" not in draft["body_text"] and "budget" not in draft["body_text"]
    assert "CFO" in draft["source_context"]["why_now"]  # the reviewer still sees it
    assert draft["generated_by"] == "template" and draft["warnings"] == []


@pytest.mark.asyncio
async def test_workbook_intro_is_used_for_linkedin():
    facts = _facts("Harbor Builders", "Marina Phase 2")
    contact = {**CONTACT, "linkedin_intro": "Hi Jordan, I follow your work in Tampa."}
    draft = await OutreachAgent().execute({"facts": facts, "contact": contact, "channel": "LINKEDIN"})
    assert (draft["body_text"], draft["generated_by"]) == ("Hi Jordan, I follow your work in Tampa.", "workbook")


@pytest.mark.asyncio
async def test_outreach_without_a_named_contact_is_refused():
    with pytest.raises(ValueError, match="named contact"):
        await OutreachAgent().execute({"facts": empty_facts("Empty Co")})


@pytest.mark.asyncio
async def test_model_draft_with_invented_figures_is_flagged():
    agent = _with(OutreachAgent(), {
        "subject": "Hello", "reasoning": "r", "body_text": "Hi Jordan, congrats on the $85M Series C. We save 40%. Talk?",
    })
    draft = await agent.execute({"facts": _facts("Harbor Builders", "Marina Phase 2")})
    assert draft["generated_by"] == "fake"
    assert all(claim in draft["warnings"][0] for claim in ("$85M", "Series C", "40%"))


@pytest.mark.asyncio
async def test_model_cannot_add_projects_or_figures_to_research(db_session, account):
    facts = await load_account_facts(db_session, account)
    agent = _with(CompanyResearchAgent(), {
        "research_summary": "Harbor raised $85M.", "projects": [{"project_name": "Invented"}], "revenue": "$1B",
    })
    result = await agent.execute({"facts": facts})
    assert [p["project_name"] for p in result["projects"]] == ["Marina District Phase 2"]
    assert result["revenue"] is None
    assert "$85M" not in result["research_summary"]
    assert result["generated_by"] == "offline" and "$85M" in result["warnings"][0]


@pytest.mark.asyncio
async def test_model_summary_is_used_when_it_sticks_to_the_facts(db_session, account):
    facts = await load_account_facts(db_session, account)
    agent = _with(CompanyResearchAgent(), {"research_summary": "Harbor Builders is building Marina District Phase 2."})
    result = await agent.execute({"facts": facts})
    assert result["generated_by"] == "fake" and result["warnings"] == []


@pytest.mark.asyncio
@pytest.mark.parametrize("reply", [LLMUnavailable("HTTP 401"), {"garbage_key": 12345}])
async def test_failed_model_call_is_reported_not_hidden(reply):
    facts = _facts("Harbor Builders", "Marina Phase 2")
    for agent, offline_name in ((CompanyResearchAgent(), "offline"), (OutreachAgent(), "template")):
        result = await _with(agent, reply).execute({"facts": facts})
        assert result["generated_by"] == offline_name
        assert "unavailable" in result["warnings"][0]


@pytest.mark.asyncio
async def test_nothing_is_sent_to_the_model_for_an_unknown_company():
    agent = _with(CompanyResearchAgent(), {"research_summary": "A leader in its field."})
    result = await agent.execute({"company_name": "Unknown Co"})
    assert agent.llm.prompts == [] and "Nothing is on file" in result["research_summary"]


TRANSCRIPT = """Riley (Facilities): We need better cost tracking. Our current reports are a bottleneck.
Sam: What is the budget?
Riley (Facilities): The budget is $200k, but I'm worried about the timeline. We want this by March.
Sam: I'll send a proposal next week."""


@pytest.mark.asyncio
async def test_offline_transcript_analysis_only_quotes_the_transcript():
    result = await MeetingIntelligenceAgent().execute({"transcript": TRANSCRIPT})
    assert result["participants"] == ["Riley (Facilities)", "Sam"]
    assert "$200k" in result["budget_signals"] and "March" in result["timeline"]
    assert result["buying_intent"] == "UNKNOWN" and result["decision_process"] == NOT_STATED
    for field in ("business_requirements", "pain_points", "objections", "next_actions"):
        assert result[field], field
        assert all(quote in TRANSCRIPT for quote in result[field])


@pytest.mark.asyncio
async def test_transcript_analysis_does_not_fill_gaps_in_the_models_answer():
    agent = _with(MeetingIntelligenceAgent(), {"summary": "A short call.", "buying_intent": "very high"})
    result = await agent.execute({"transcript": "Sam: Hello."})
    assert result["buying_intent"] == "UNKNOWN" and result["deal_signals"] == [] and result["timeline"] == NOT_STATED
