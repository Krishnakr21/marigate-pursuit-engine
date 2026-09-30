# From workbook to meeting

What a user does, step by step. The code behind it is described in [AGENT_WORKFLOWS.md](AGENT_WORKFLOWS.md).

| Step | Who | What happens |
|---|---|---|
| 1. Import a workbook, or type a company name | Person | A workbook brings accounts, projects, contacts and open roles. A typed name starts with no data, so add a contact on the account's page. |
| 2. Start a pursuit | Person | Name a company on the **Live stream** page or the dashboard, or press **Score and draft a message** on the account's page |
| 3. Brief, contacts, score | Agents | Built from the records on file. Gaps are listed. |
| 4. Draft | Agent | One message to the best contact. No contact on file means no draft. |
| 5. Review | Person | Approve, edit and approve, or reject |
| 6. Send | **Simulated** | The app marks it as delivered. Send the real message yourself. |
| 7. Arrange a meeting | Person | Record the date and link on the **Meetings** page |
| 8. Paste the transcript | Person | The meeting agent lists needs, problems, objections and next steps |
| 9. Decide what is next | Person | The first suggested next step is saved on the account |

## Stages the app sets

| Stage | Set on | When |
|---|---|---|
| `TARGET` | Account | Created from a typed company name |
| `IDENTIFIED` | Account, lead | Imported from a workbook, or a new lead |
| `RESEARCHED` | Account | Brief written, or a pursuit scored it LOW |
| `QUALIFIED` | Account | A pursuit scored it MEDIUM or HIGH |
| `CONTACT_IDENTIFIED` | Lead | A pursuit drafted a message |
| `OUTREACH_SENT` | Lead | A message was approved |
| `MEETING_SCHEDULED` | Lead | A meeting was recorded |
| `TRANSCRIPT_ANALYZED` | Account, lead | A transcript was saved |

There is no screen for marking an account as won or lost.
