# Agent registry

`app/agents/init_agents.py` registers four agents at startup. The **Agent registry** page and `GET /api/v1/agents` show them:

| ID | Name |
|---|---|
| `company_research_agent` | Company Research Agent |
| `lead_scoring_agent` | Lead Scoring Agent |
| `lead_discovery_agent` | Lead Discovery Agent |
| `meeting_intelligence_agent` | Meeting Intelligence Agent |

The other agents in [AGENTS.md](AGENTS.md) are not registered. The supervisor creates them directly.

## Fields

| Field | Meaning |
|---|---|
| `agent_id`, `name`, `version` | Identity |
| `capabilities`, `supported_tasks` | Descriptive labels. Nothing is routed by them. |
| `status` | `HEALTHY`, or `DEGRADED` when the last run failed. An agent that has not run yet is `HEALTHY`. |
| `total_invocations`, `successful_invocations`, `failed_invocations` | Runs since the backend started |
| `last_execution_latency_ms` | Duration of the last run |
| `last_heartbeat` | Start time of the last run, or of the backend if there has been none |
| `total_tokens_used`, `estimated_cost_usd` | Always 0. Nothing fills them in. |

The registered agents are the ones that do the work, so the counts are real. They are kept in memory and return to zero
on restart. Evaluation runs use separate agents and are not counted.

The `agent_registry` table is written once at startup. Read the API for current numbers.
