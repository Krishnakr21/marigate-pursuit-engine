# Architecture

## Overview

```mermaid
flowchart LR
    UI["Next.js frontend"] -->|"HTTP + JWT"| API["FastAPI routers"]
    UI -->|"Server-sent events"| API
    API --> Pursuit["Pursuit workflow"]
    API --> Cadence["Cadence engine"]
    API --> Excel["Excel import and export"]
    Pursuit --> Agents
    Cadence --> Agents
    Agents -->|"optional"| LLM["Language model"]
    Pursuit --> Gate["Approval gate"]
    Cadence --> Gate
    Gate --> Providers["Email, LinkedIn, calendar (simulated)"]
    Pursuit --> DB[("PostgreSQL or SQLite")]
    Cadence --> DB
    Gate --> DB
    Excel --> DB
```

## Principles

1. **Agents prepare, people decide.** Nothing that reaches a customer runs without an approved `Approval` record. The
   rule is enforced in the backend, not in the interface.
2. **Work from facts on file.** `app/agents/facts.py` loads everything known about an account from the database, and
   that is all an agent may state. Unknown fields stay empty and are listed as missing. A language model also gets
   notes from your [playbooks](docs/KNOWLEDGE_AND_RAG.md), as advice and not as facts.
3. **Say how text was made.** Every brief, draft and analysis carries `generated_by` and `warnings`. When a language
   model fails, the app uses a template and says so.
4. **Tenants are separate.** Every record has a `tenant_id`, which comes from the signed login token.

## A pursuit

`app/workflows/pursuit.py` runs the supervisor agent and stores what it produced.

```mermaid
sequenceDiagram
    participant U as User
    participant P as Pursuit workflow
    participant S as Supervisor agent
    participant G as Approval gate

    U->>P: POST /accounts/pursue or /stream/pursuit
    P->>S: Facts on file for the account
    S->>S: Research, contacts, score
    alt No named contact on file
        S-->>U: NEEDS_CONTACT, nothing drafted
    else
        S->>S: Draft a message
        P->>G: Store the draft as PENDING
        P-->>U: APPROVAL_REQUIRED
        U->>G: Approve, edit and approve, or reject
    end
```

`POST /stream/pursuit` does the same work and sends each step to the browser as it finishes. A new draft for the same
contact replaces an older one that is still waiting.

## A cadence

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> ACTIVE: step without a message
    ACTIVE --> WAITING_APPROVAL: step drafts a message
    WAITING_APPROVAL --> ACTIVE: approved, moves to the next step
    WAITING_APPROVAL --> PAUSED: rejected, expired or paused
    ACTIVE --> PAUSED: paused
    PAUSED --> ACTIVE: resumed
    PAUSED --> WAITING_APPROVAL: resumed with a draft still waiting
    ACTIVE --> COMPLETED: last step done
    WAITING_APPROVAL --> COMPLETED: last step approved
    COMPLETED --> [*]
```

Only an approval moves a cadence past a message. Running, pausing or resuming it cannot. After a rejection the cadence
stays on the same step, and resuming it writes a new draft.

## Fit score

Rule-based, in `app/agents/lead_scoring/scoring.py`:

| Factor | Points |
|---|---|
| Project on file (or only a note about active work) | 25 (15) |
| Why-now signal that mentions funding (or any other) | 20 (12) |
| Construction, engineering or enterprise industry (or any other known one) | 25 (15) |
| Best contact is C-level or VP, director or head, other | 15, 10, 5 |
| Company size: 500 or more, or smaller | 15, 10 |

75 and over is HIGH, 50 to 74 is MEDIUM, below 50 is LOW. Missing data earns no points. `confidence` is the share of
the five factors that had data.

## Not in use

The in-memory event bus receives events from pursuits and approvals, but nothing subscribes to it. The Redis memory
classes in `app/memory` work and are tested, but no agent calls them.
