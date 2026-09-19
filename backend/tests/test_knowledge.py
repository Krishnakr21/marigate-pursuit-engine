import pytest
from httpx import AsyncClient

from app.agents.company_research import CompanyResearchAgent
from app.agents.facts import load_account_facts
from app.agents.outreach import OutreachAgent
from app.domain.models.models import KnowledgeDocument, Tenant
from app.integrations.llm.provider import BaseLLMProvider
from app.knowledge.rag_engine import BUILT_IN, knowledge_service

OURS, THEIRS = "tenant_marigate_default", "tenant_elsewhere"


@pytest.fixture(autouse=True)
def _clean_index():
    yield
    knowledge_service._knowledge_base = list(BUILT_IN)


class RecordingModel(BaseLLMProvider):
    name, model, is_live = "fake", "fake-1", True

    def __init__(self, reply):
        self.reply, self.prompts = reply, []

    async def generate_json(self, prompt, schema=None):
        self.prompts.append(prompt)
        return self.reply


async def _store_documents(db):
    """One construction playbook each for our tenant and another one, only in the database."""
    db.add(Tenant(id=THEIRS, name="Elsewhere"))
    await db.flush()
    for tenant, words in ((OURS, "Ask who signs off change orders. Mention our 30% faster closeout."), (THEIRS, "Secret of another team.")):
        db.add(KnowledgeDocument(
            tenant_id=tenant, title=f"Construction outreach {tenant}", document_type="PLAYBOOK",
            content=f"Construction outreach, cost management, project controls. {words}",
        ))
    await db.commit()
    await knowledge_service.load_documents(db)


@pytest.mark.asyncio
async def test_knowledge_service_search():
    results = knowledge_service.search("expansion software")
    assert len(results) > 0
    assert any("expansion" in r["content"].lower() or "playbook" in r["title"].lower() for r in results)


@pytest.mark.asyncio
async def test_knowledge_ingest_and_search_api(client: AsyncClient, auth_headers):
    # Test Ingestion Endpoint
    payload = {
        "title": "Marigate Scaling Standard Operating Procedure",
        "document_type": "PLAYBOOK",
        "content": "Paragraph 1: Executive playbook for pursuit.\n\nParagraph 2: Detailed guidelines for sales teams."
    }
    response = await client.post("/api/v1/knowledge/ingest", json=payload, headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == payload["title"]
    assert data["chunks_created"] == 2

    # Test Search Endpoint
    search_res = await client.get("/api/v1/knowledge/search?q=guidelines", headers=auth_headers)
    assert search_res.status_code == 200
    search_data = search_res.json()
    assert len(search_data) > 0

    # Test List Documents Endpoint
    docs_res = await client.get("/api/v1/knowledge/documents", headers=auth_headers)
    assert docs_res.status_code == 200
    docs_data = docs_res.json()
    assert len(docs_data) > 0


@pytest.mark.asyncio
async def test_stored_documents_are_searchable_after_a_restart(client, db_session, account, auth_headers):
    await _store_documents(db_session)
    res = await client.get("/api/v1/knowledge/search?q=construction outreach", headers=auth_headers)
    titles = [doc["title"] for doc in res.json()]
    assert titles[0] == f"Construction outreach {OURS}"
    assert f"Construction outreach {THEIRS}" not in titles
    await knowledge_service.load_documents(db_session)  # loading twice does not list anything twice
    assert len(knowledge_service._knowledge_base) == len(BUILT_IN) + 2


@pytest.mark.asyncio
async def test_agents_give_the_model_their_own_teams_notes(db_session, account):
    await _store_documents(db_session)
    payload = {"facts": await load_account_facts(db_session, account), "tenant_id": OURS}
    research, outreach = CompanyResearchAgent(), OutreachAgent()
    research.llm = RecordingModel({"research_summary": "Harbor Builders is building Marina District Phase 2."})
    outreach.llm = RecordingModel({
        "subject": "Hello", "body_text": "Hi Jordan, we offer 30% faster closeout. Shall we talk?", "reasoning": "r",
    })
    await research.execute(payload)
    draft = await outreach.execute(payload)
    for prompt in (research.llm.prompts[0], outreach.llm.prompts[0]):
        assert "Ask who signs off change orders" in prompt and "not facts about this account" in prompt
        assert "Secret of another team" not in prompt
    assert OURS in draft["source_context"]["playbook_notes"]
    # A figure from the notes is not a fact about the account, so the reviewer is warned.
    assert "30%" in draft["warnings"][0]


@pytest.mark.asyncio
async def test_a_template_does_not_claim_to_have_used_the_notes(db_session, account):
    await _store_documents(db_session)
    draft = await OutreachAgent().execute({"facts": await load_account_facts(db_session, account), "tenant_id": OURS})
    assert draft["generated_by"] == "template" and draft["source_context"]["playbook_notes"] is None
