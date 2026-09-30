# Marigate

A sales pursuit workspace. You import an Excel workbook of target accounts. Agents turn each account into a short
brief, score how well it fits, and draft a first message. A person approves, edits or rejects every message.

- **Backend:** Python 3.13, FastAPI, SQLAlchemy (SQLite for local use, PostgreSQL for deployment)
- **Frontend:** Next.js 14, TypeScript, Tailwind CSS

## Quick start

### With Docker

```bash
docker compose up --build
```

Open http://localhost:3000. The containers use their own PostgreSQL database, and its data survives restarts.

### Without Docker

You need Python 3.11 or newer and Node.js 18 or newer. In one terminal:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
PYTHONPATH=. uvicorn app.main:app --port 8000
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000. The database and its starter users are created the first time the backend starts.

### Sign in

| Email | Role | Can approve drafts |
|---|---|---|
| `admin@marigate.example` | Admin | Yes |
| `reviewer@marigate.example` | Reviewer | Yes |
| `rep@marigate.example` | Sales rep | No |

The password is `password123` unless you set `SEED_USER_PASSWORD` before the first start. It is public, so change it
before anyone else can reach the app.

### Load the sample data

Open **Excel import**, choose `Marigate_Pursuit_Engine_Sample.xlsx` from the repository root, and import it. You get 72
accounts, 69 named contacts, 224 open roles and 17 projects. Importing it again adds nothing.
Every company, person, project and link in it is made up.

### Or start with one company

Press **Pursue an account** on the dashboard and type a company name. It is added with no data, so open its page, add a
contact, and press **Score and draft a message**.

## Connect a language model

Without an API key the app works from templates and rules, and says so in the sidebar. To have a model write the briefs
and drafts, copy `.env.example` to `.env` and set one key:

```bash
GROQ_API_KEY=...     # or OPENAI_API_KEY, or GROK_API_KEY for xAI
```

Restart the backend. [docs/LLM_PROVIDER.md](docs/LLM_PROVIDER.md) lists the default models and how to change them.
The model also gets advice from your sales playbooks, which you add through the API
([docs/KNOWLEDGE_AND_RAG.md](docs/KNOWLEDGE_AND_RAG.md)).

## What happens to an account

1. **Research** builds a brief from the records on file and lists what is missing.
2. **Scoring** rates the fit from 0 to 100 with fixed rules. The same data always gives the same score.
3. **Contact ranking** picks a named person on file, by the workbook's priority first and then by seniority. With nobody on file, the run stops here until you add a contact on the account's page.
4. **Drafting** writes an email or LinkedIn message. Figures that are not in the account data are flagged.
5. **Approval** holds the draft until a reviewer decides. Drafts nobody reviews expire after 48 hours.

A **cadence** repeats steps 4 and 5 over a planned series of touches. It cannot move past a message that has not been
approved.

## What it does not do yet

- **It does not send anything.** Approved emails, LinkedIn messages and meeting invitations are recorded as delivered by
  a simulated provider. The real integrations would go in `backend/app/integrations/`.
- **It does not search the web.** Research covers only what is on file.
- **It does not record replies**, so the response rate stays empty.
- **Cadence steps do not start by themselves.** The dates are a plan, and a person starts each step.

[docs/REMAINING_GAPS.md](docs/REMAINING_GAPS.md) has the full list.

## Tests

```bash
cd backend
pip install ruff
PYTHONPATH=. pytest
ruff check app tests
```

```bash
cd frontend
npm run build
```

## Where things are

```
backend/app/
  agents/         research, scoring, contact ranking, drafting, transcript analysis
  approvals/      the approval gate
  workflows/      a single pursuit, and cadences
  excel/          import and export
  evaluation/     checks the agents against sample accounts with known answers
  integrations/   language models, and the simulated email, LinkedIn and calendar providers
  api/v1/         HTTP endpoints
frontend/src/
  app/            one folder per page
  components/     shared parts
  lib/            API client, product name
```

To change the look, edit the colours and fonts at the top of `frontend/src/app/globals.css`. The product name shown in
the interface is in `frontend/src/lib/brand.ts`.

## Documentation

- [Architecture](ARCHITECTURE.md)
- [Agents](docs/AGENTS.md) and [workflows](docs/AGENT_WORKFLOWS.md)
- [Approvals](docs/HUMAN_IN_THE_LOOP.md)
- [API](docs/API.md)
- [Security](docs/SECURITY.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Evaluation](docs/EVALUATION.md)
- [Playbook notes](docs/KNOWLEDGE_AND_RAG.md)
- [Data model](docs/DATA_MODEL.md)

## License

Apache License 2.0, see [LICENSE](LICENSE). This is a modified version of an
Apache-licensed project. [NOTICE](NOTICE) lists what was changed.
