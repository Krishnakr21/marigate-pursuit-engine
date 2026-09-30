# Agent workflows

There are two workflows. The diagrams are in [ARCHITECTURE.md](../ARCHITECTURE.md).

## Pursuit

`app/workflows/pursuit.py`, started by `POST /accounts/pursue` or `POST /stream/pursuit`.

1. Load the account's facts from the database. A company name that is not on file is added as a new account first.
2. The supervisor calls Research, Lead Discovery, Lead Scoring and Outreach in turn, as ordinary function calls.
3. If no named contact is on file, the run stops with `NEEDS_CONTACT` and nothing is drafted. Add a contact on the
   account's page and run it again.
4. Otherwise the draft is stored with a `PENDING` approval and the run returns `APPROVAL_REQUIRED`. An older draft for
   the same contact that is still waiting is expired.
5. The brief, the score and the pipeline stage are saved.

When a reviewer approves the draft, the simulated provider marks it as delivered and a meeting is proposed with
placeholder times.

## Cadence

`app/workflows/cadence.py`. It can be created for an account on file or for a new company name. The default plan:

| Planned day | Step | Needs approval |
|---|---|---|
| 1 | Account brief | No |
| 3 | Introduction email | Yes |
| 6 | LinkedIn follow-up | Yes |
| 10 | Propose a meeting | No |

If the contact has no email address, the email step is drafted for LinkedIn and says so.

The days are a plan. No scheduler runs them, so a person starts each step. A step that needs approval holds the cadence
until someone decides:

- **Approved:** the cadence moves to the next step, or completes after the last one.
- **Rejected or expired:** the cadence pauses on the same step. Resuming it writes a new draft.

Any step that contacts a customer needs approval, even if a custom plan says it does not.
