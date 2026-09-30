# Agents

The agents are plain Python classes under `backend/app/agents/`. Each one extends `BaseAgent`, which logs every run and
counts runs, failures and duration.

An agent works from the account's records, loaded by `app/agents/facts.py`. It has no web access, does not write to the
database, and cannot send anything. When a language model is connected, Research and Outreach also give it notes from your
playbooks ([KNOWLEDGE_AND_RAG.md](KNOWLEDGE_AND_RAG.md)).

## In use

| Agent | What it does | Uses a language model |
|---|---|---|
| Supervisor | Runs the agents below in order for one pursuit and asks for approval | No |
| Planner | Returns the fixed list of steps in a pursuit | No |
| Company Research | Writes a brief from the records on file and lists the missing fields | If connected |
| Lead Discovery | Lists the named contacts on file: workbook priority first, then seniority | No |
| Lead Scoring | Rates the fit from 0 to 100 with fixed rules ([table](../ARCHITECTURE.md#fit-score)) | No |
| Outreach | Drafts one email or LinkedIn message. It is always `PENDING`. | If connected |
| Meeting Intelligence | Pulls needs, problems, objections and next steps out of a pasted transcript | If connected |
| Analytics | Counts accounts, contacts, approvals and meetings for the dashboard | No |

Without a model, Research and Outreach fill in templates, and Meeting Intelligence quotes the transcript sentences that
match its patterns. `generated_by` in the output says which method was used.

**Checks on model output.** If a model's brief contains a figure that is not on file, the brief is discarded and the
template is used. If a draft does, the draft is kept, gets a warning, and is marked HIGH risk for the reviewer.

**Channel.** The Outreach agent picks email only when there is an address on file and the workbook prefers email or
there is no LinkedIn link. Otherwise it picks LinkedIn.

## Not in use

| Agent | Status |
|---|---|
| Follow-up | Calculates a due date. No workflow calls it. Cadences handle follow-ups. |
| Meeting Scheduler | Proposes simulated time slots. No workflow calls it. |
| CRM / Pipeline | Returns a status and changes nothing. No CRM is connected. |

## Tests

`tests/test_agents.py`, `test_grounding.py`, `test_scoring.py`, `test_analytics_agent.py` and `test_e2e_pursuit.py`.
