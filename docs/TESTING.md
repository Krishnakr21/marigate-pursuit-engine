# Testing

## Backend

```bash
cd backend
PYTHONPATH=. .venv/bin/pytest -q
.venv/bin/ruff check .
```

The tests use a temporary SQLite database and never call a language model, even when your `.env` contains an API key.
GitHub Actions runs both on pull requests and on pushes to `main`.

| Area | Files in `backend/tests/` |
|---|---|
| Login, roles, tenants | `test_auth_required`, `test_rbac_tenancy`, `test_startup` |
| Approval gate and cadences | `test_approvals`, `test_approvals_api_extended`, `test_hitl_expiry`, `test_workflows_cadence` |
| Agents stay within the facts on file | `test_grounding`, `test_agents`, `test_scoring`, `test_llm_providers` |
| Playbook notes | `test_knowledge`, `test_knowledge_api_extended` |
| Pursuits and the live stream | `test_e2e_pursuit`, `test_streaming_api` |
| Import and export | `test_excel`, `test_excel_advanced`, `test_excel_exporter_and_api`, `test_excel_reimport` |
| Evaluation and analytics | `test_evaluation`, `test_analytics_agent`, `test_analytics_api` |
| Other endpoints | `test_accounts_api`, `test_accounts_api_extended`, `test_contacts_api`, `test_meetings_api_extended`, `test_additional_apis` |
| Agent registry, audit, limits, logs | `test_registry_startup`, `test_agent_registry_extended`, `test_audit_logging`, `test_audit_and_seeds`, `test_rate_limit`, `test_observability` |
| Parts no agent uses yet | `test_events`, `test_event_bus_advanced`, `test_memory_components` |

## Frontend

There are no automated frontend tests. Check types and the build with:

```bash
cd frontend
npx tsc --noEmit
npm run build
```

## Not covered by the automated tests

- Requests to a real language model
- PostgreSQL. The tests use SQLite.
- The Docker images
