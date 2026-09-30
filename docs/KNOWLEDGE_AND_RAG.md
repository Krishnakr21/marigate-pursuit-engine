# Knowledge search

`app/knowledge/rag_engine.py` is a keyword search over three built-in notes and any documents you add. It has no
embeddings and no vector search.

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/knowledge/ingest` | Add a document (ADMIN only). It is split into paragraphs and stored. |
| `GET /api/v1/knowledge/search` | Return the documents that share the most words with the query |
| `GET /api/v1/knowledge/documents` | List your tenant's documents |

There is no screen for adding documents. Use the API, or the interactive reference at `/docs`.

## How agents use it

When a language model is connected, the Research and Outreach agents search for the account's industry and the service to
offer. The two best matches go into the prompt as advice on tone and angle, up to 1,500 characters each.

- The prompt says the notes are not facts about the account and must not be quoted.
- A figure that appears only in a note still counts as unsupported. The brief is discarded, or the draft is flagged.
- The reviewer sees which notes the model was given, under **Playbook notes the model was given**.
- Agents see the built-in notes and their own tenant's documents, never another tenant's.

Without a model, briefs and drafts come from templates and the notes are not used.

## Limits

The search index is in memory. It is rebuilt from the database when the backend starts, so documents survive a restart.
With more than one backend process, a new document reaches the others only when they restart.
