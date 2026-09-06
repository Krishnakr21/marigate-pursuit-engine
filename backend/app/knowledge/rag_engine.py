import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.models import KnowledgeDocument

# General advice only. Agents read these, so nothing here may claim a service, figure or result.
BUILT_IN: list[dict[str, Any]] = [
    {
        "id": "kb_playbook_01",
        "title": "Expansion playbook",
        "category": "sales_playbook",
        "content": "For a company that is building or expanding, open with one project that is on file and ask how its next phase is being planned. Connect that to the service to lead with. Do not promise savings or results.",
        "keywords": ["expansion", "growth", "construction", "development", "project", "projects"]
    },
    {
        "id": "kb_playbook_02",
        "title": "Modernization playbook",
        "category": "sales_playbook",
        "content": "For a company replacing older systems or ways of working, ask what slows the team down today before naming a service. Offer a short conversation, not a full proposal.",
        "keywords": ["technology", "legacy", "modernization", "systems", "software"]
    },
    {
        "id": "kb_outreach_01",
        "title": "First message to a senior leader",
        "category": "outreach_template",
        "content": "Subject: Introduction: {project_name}\nBody: Hello {first_name}, I'm getting in touch about {project_name} in {location}. Would a short call to see whether we can help be useful?",
        "keywords": ["outreach", "template", "email", "linkedin", "executive"]
    }
]

_IGNORED_WORDS = {"and", "the", "for", "with", "from", "into", "about", "this", "that"}
_MAX_NOTE = 1500  # characters of one document that go into a prompt


def _words(text: str) -> list[str]:
    """Distinct words in reading order, without the ones too common to mean anything."""
    found = re.findall(r"[\w-]+", text.lower())
    return list(dict.fromkeys(word for word in found if len(word) > 2 and word not in _IGNORED_WORDS))


class KnowledgeService:
    """
    In-memory keyword search over the built-in notes and each tenant's own documents.

    The research and outreach agents use it to give the language model your team's advice.
    """
    def __init__(self):
        self._knowledge_base: list[dict[str, Any]] = list(BUILT_IN)

    async def load_documents(self, db: AsyncSession) -> None:
        """Rebuild the index from the stored documents. Runs at startup, because the index is only in memory."""
        documents = (
            await db.execute(select(KnowledgeDocument).order_by(KnowledgeDocument.created_at))
        ).scalars().all()
        self._knowledge_base = list(BUILT_IN)
        for document in documents:
            self.add(document)

    def add(self, document: KnowledgeDocument) -> None:
        self._knowledge_base.append({
            "id": document.id,
            "tenant_id": document.tenant_id,
            "title": document.title,
            "category": document.document_type.lower(),
            "content": document.content,
            "keywords": _words(document.content)[:20],
        })

    def search(self, query: str, top_k: int = 2, tenant_id: str | None = None) -> list[dict[str, Any]]:
        """Best keyword matches from the built-in notes and this tenant's documents. Empty when nothing matches."""
        query_words = _words(query)
        scored = []
        for doc in self._knowledge_base:
            if doc.get("tenant_id") not in (None, tenant_id):
                continue
            doc_text = (doc["title"] + " " + doc["content"]).lower()
            score = sum(1 for word in query_words if word in doc_text)
            score += sum(2 for keyword in doc["keywords"] if keyword in query_words)
            if score:
                scored.append((score, doc))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [doc for _, doc in scored[:top_k]]

    def advice_for_prompt(self, query: str, tenant_id: str | None) -> tuple[str, list[str]]:
        """A prompt line with the best matching notes, and their titles. Both empty when nothing matches."""
        notes = self.search(query, tenant_id=tenant_id)
        if not notes:
            return "", []
        text = "\n".join(f"- {note['title']}: {note['content'][:_MAX_NOTE]}" for note in notes)
        return (
            "Your team's playbook notes, for tone and angle only. They are not facts about this account. "
            f"Never quote them or take a name, figure or claim from them:\n{text}\n"
        ), [note["title"] for note in notes]


knowledge_service = KnowledgeService()
