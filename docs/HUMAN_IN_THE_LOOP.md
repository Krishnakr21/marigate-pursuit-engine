# Approvals

Agents prepare messages. People decide whether they go out. The backend enforces this in `app/approvals/engine.py`,
whatever the interface shows.

## States

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> APPROVED: reviewer approves, with or without edits
    PENDING --> REJECTED: reviewer rejects with a reason
    PENDING --> EXPIRED: 48 hours pass, or a newer draft replaces it
    APPROVED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
```

A decision is final. A draft that is not `PENDING` cannot be approved or rejected.

## Who can decide

ADMIN, SALES_MANAGER and REVIEWER. A SALES_REP can create drafts but gets a 403 when approving or rejecting. A reviewer
can approve a draft they requested themselves.

## Risk

| Level | When |
|---|---|
| HIGH | The draft has warnings, such as a figure that is not on file |
| MEDIUM | Every other draft |

## What a decision does

- **Approve:** the message goes to the provider, which is simulated, so nothing leaves the app. The message, lead and
  audit log are updated. Edits are stored with the text before and after, and
  **History** shows the original.
- **Reject:** the reason is stored. Nobody rewrites the draft automatically. Run the pursuit again, or resume the
  cadence, to get a new one.
- **In a cadence:** only an approval moves it to the next step ([AGENT_WORKFLOWS.md](AGENT_WORKFLOWS.md)).

If an approved email has no recipient address, the approval fails and the draft stays pending.
