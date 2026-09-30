# Database

SQLAlchemy 2 (async) with PostgreSQL in Docker, or SQLite when `DATABASE_URL` is not set. Tables are created at startup.
There are no migration files ([REMAINING_GAPS.md](REMAINING_GAPS.md)).

| Table model | Holds |
|---|---|
| `Tenant`, `User` | Workspaces, and the people who sign in |
| `Company` | Target accounts |
| `CompanyProject` | Projects at an account |
| `Contact` | Named people, and open roles nobody has been found for |
| `Lead` | Fit score, reasons and stage for an account and contact |
| `OutreachMessage` | Drafted and approved messages |
| `Approval` | Review decisions |
| `CadenceWorkflow` | Cadences: plan, current step and history |
| `Meeting` | Proposed and arranged meetings, and transcripts |
| `WorkbookImport` | Import history and warnings |
| `AuditLog` | See [AUDIT_LOGGING.md](AUDIT_LOGGING.md) |
| `AgentRegistryItem` | See [AGENT_REGISTRY.md](AGENT_REGISTRY.md) |
| `KnowledgeDocument`, `KnowledgeChunk` | Documents added through the API |
| `CompanySignal`, `Followup`, `DomainEventLog` | Nothing. The app does not write to these tables. |

Fields are listed in [DATA_MODEL.md](DATA_MODEL.md).
