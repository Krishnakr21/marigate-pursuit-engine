# Language models

Set one key in `.env` and restart the backend. The sidebar and `GET /api/v1/agents/mode` show which model is in use.

| `LLM_PROVIDER` | Key | Default model |
|---|---|---|
| `groq` | `GROQ_API_KEY`, or `GROK_API_KEY` if it starts with `gsk_` | `openai/gpt-oss-120b` |
| `grok` (xAI) | `GROK_API_KEY` | `grok-4.7` |
| `openai` | `OPENAI_API_KEY` | `gpt-6-luna` |
| `offline` (or `mock`) | none | none, uses templates |
| `auto` (default) | whichever is set | that provider's default |

`LLM_MODEL` replaces the default model. Providers retire models, so check this first if every reply fails.

All three are called through their OpenAI-style chat completions endpoint and asked for a JSON reply. This has been
tested with simulated replies only, not with a real key.

## What the model may do

It writes prose: the account brief, the message, and the summary of a transcript. It does not decide the fit score, pick
the contact or approve anything. It is given the facts on file and advice from your playbooks ([KNOWLEDGE_AND_RAG.md](KNOWLEDGE_AND_RAG.md)).
Its text is checked against the facts (see [FAILURE_RECOVERY.md](FAILURE_RECOVERY.md)). Account data and those notes are
sent to the provider you choose.
