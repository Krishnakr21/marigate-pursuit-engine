# API

Base path: `/api/v1`. Interactive reference: `http://localhost:8000/docs`.

Every endpoint needs `Authorization: Bearer <token>`, except `POST /auth/login`, and `GET /` and `GET /health`,
which have no base path. All data is limited to the tenant in the token.

| Endpoint | Purpose |
|---|---|
| `POST /auth/login` | Exchange an email and password for a token |
| `GET /accounts`, `GET /accounts/{id}` | List accounts, or read one |
| `POST /accounts/{id}/research` | Refresh the account brief |
| `POST /accounts/pursue` | Run a full pursuit. Creates the account if the name is new. |
| `POST /stream/pursuit` | The same run, sent step by step as server-sent events. Also creates the account if the name is new. |
| `GET /stream/events` | Live events for your tenant |
| `POST /stream/broadcast` | Send an event to your tenant's listeners |
| `GET /contacts`, `GET /contacts/{id}` | Contacts and open roles. Add `?company_id=` for one account. |
| `POST /contacts` | Add a person to an account: `company_id`, first and last name, job title, and optionally an email and LinkedIn link |
| `GET /leads`, `GET /leads/{id}` | Leads with fit score and reasons |
| `GET /outreach` | Drafted and approved messages |
| `POST /outreach/draft` | Draft a message without storing it or asking for approval |
| `GET /approvals` | Approvals, optionally filtered with `?status=PENDING` |
| `POST /approvals/{id}/approve` | Approve, optionally with edits. **Reviewers only.** |
| `POST /approvals/{id}/reject` | Reject with a reason. **Reviewers only.** |
| `POST /workflows/cadence` | Create a cadence for a `company_id` or a `company_name`. Creates the account if the name is new. |
| `GET /workflows/cadence`, `GET /workflows/cadence/{id}` | List cadences, or read one |
| `POST /workflows/cadence/{id}/step`, `/pause`, `/resume` | Run the current step, pause or resume |
| `GET /meetings`, `POST /meetings` | List meetings, or record one you arranged |
| `POST /meetings/transcript` | Analyse a transcript. Saved only when `meeting_id` is given. |
| `POST /meetings/propose` | Return placeholder meeting times |
| `POST /excel/inspect` | Preview a workbook without importing it |
| `POST /excel/import` | Import a workbook. Importing it again updates records and adds no duplicates. |
| `GET /excel/export` | Download the pipeline as a workbook |
| `GET /analytics`, `GET /analytics/dashboard` | Counts and rates |
| `POST /eval/run` | Run the evaluation ([EVALUATION.md](EVALUATION.md)) |
| `GET /agents`, `GET /agents/mode` | Registered agents, and whether a language model is connected |
| `GET /audit-logs` | Audit log |
| `POST /knowledge/ingest` | Add a document. **ADMIN only.** |
| `GET /knowledge/search`, `GET /knowledge/documents` | Search or list documents |

"Reviewers" are the roles ADMIN, SALES_MANAGER and REVIEWER.

| Status | Meaning |
|---|---|
| 400 | The request is not allowed now, such as running a step that is waiting for approval |
| 401 | Missing, invalid or expired token |
| 403 | Your role may not do this |
| 404 | Not found in your tenant |
| 409 | That person or email address is already on file for the account |
| 422 | A field is missing or has the wrong type |
| 429 | More than 120 requests in a minute from one IP address |
