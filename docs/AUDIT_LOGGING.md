# Audit log

Stored in the `audit_logs` table, shown on the **Audit trail** page and returned by `GET /api/v1/audit-logs`.

| Action | Recorded when |
|---|---|
| `AUTH_LOGIN_SUCCESS`, `AUTH_LOGIN_FAILED` | Someone signs in, or fails to |
| `ACCOUNT_CREATED` | A pursuit or a new cadence names a company that is not on file yet |
| `CONTACT_CREATED` | Someone adds a contact by hand |
| `PURSUIT_TRIGGERED` | A pursuit finishes, with its outcome |
| `HITL_APPROVAL_SEND_EMAIL`, `HITL_APPROVAL_SEND_LINKEDIN` | A draft is approved, with any edits and the provider's reply |
| `HITL_APPROVAL_BOOK_MEETING` | A meeting approval is approved. No workflow creates these yet. |
| `HITL_REJECTION` | A draft is rejected, with the reason |

Each entry has the tenant, the user, the record it concerns, details and a time.

**Not recorded:** imports, exports, transcript analysis, cadence steps, and drafts that expire.

**Redaction.** `record_audit_log` in `app/core/audit.py` replaces the values of fields named `password`, `token`, `jwt`,
`secret`, `api_key` or `groq_api_key`. It checks top-level field names only. Pursuit and approval entries are written
without it.

**Not tamper-proof.** The log is an ordinary table. Anyone who can write to the database can change it.
