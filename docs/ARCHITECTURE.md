# Architecture

The full description is in [ARCHITECTURE.md](../ARCHITECTURE.md) in the repository root. This page is a map of the code.

| Path | Contents |
|---|---|
| `backend/app/agents/` | The agents ([AGENTS.md](AGENTS.md)), the facts they work from, and the registry |
| `backend/app/api/v1/` | HTTP endpoints ([API.md](API.md)) |
| `backend/app/approvals/` | The approval gate |
| `backend/app/core/` | Settings, login, database, audit log |
| `backend/app/domain/` | Database models and request and response schemas |
| `backend/app/evaluation/` | Sample accounts and the checks run on them |
| `backend/app/events/` | In-memory event bus |
| `backend/app/excel/` | Workbook import and export |
| `backend/app/integrations/` | Language models, and simulated email, LinkedIn and calendar |
| `backend/app/knowledge/` | Keyword search over playbook notes ([KNOWLEDGE_AND_RAG.md](KNOWLEDGE_AND_RAG.md)) |
| `backend/app/memory/` | Redis-backed memory, not used by any agent |
| `backend/app/seeds/` | Starter tenant and users |
| `backend/app/workflows/` | Pursuits and cadences |
| `frontend/src/app/` | One folder per page |
| `frontend/src/components/` | Page frame, login guard and shared parts |
| `frontend/src/lib/` | API client, session, formatting, product name |

It is one backend process and one frontend process, not a set of microservices.
