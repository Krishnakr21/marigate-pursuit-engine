# Data model

The main tables, from `backend/app/domain/models/models.py`. For the full list see [DATABASE.md](DATABASE.md).

Every table here has an `id` and a `tenant_id`, which are not repeated below. All except `AuditLog` also have `created_at`.

## `Company`

A target account.

| Field | Type | Notes |
|---|---|---|
| `name` | text |  |
| `domain` | text |  |
| `industry` | text |  |
| `sector` | text |  |
| `size` | text |  |
| `location` | text |  |
| `revenue` | text |  |
| `priority` | text |  |
| `hq_focus` | text |  |
| `active_upcoming_work` | text |  |
| `why_now_signal` | text |  |
| `recommended_service` | text |  |
| `lead_service` | text |  |
| `named_contacts_str` | text |  |
| `relationship_stage` | text |  |
| `timing` | text |  |
| `recommended_next_action` | text |  |
| `company_source` | text |  |
| `project_source` | text |  |
| `notes` | text |  |
| `coverage_pct` | number |  |
| `research_summary` | text |  |
| `research_confidence` | number | share of the brief's fields that are on file, 0 to 1 |
| `raw_source_data` | JSON |  |
| `pipeline_stage` | text | see [WORKFLOW.md](WORKFLOW.md) |
| `owner_id` | text | links to `users` |
| `updated_at` | time |  |

## `CompanyProject`

A project at an account.

| Field | Type | Notes |
|---|---|---|
| `company_id` | text | links to `companies` |
| `project_name` | text |  |
| `project_type` | text |  |
| `budget` | text |  |
| `timeframe` | text |  |
| `location` | text |  |
| `stage` | text |  |
| `sector` | text |  |
| `scale_context` | text |  |
| `expected_completion` | text |  |
| `lead_quality` | text |  |
| `source` | text |  |
| `description` | text |  |
| `status` | text |  |
| `source_url` | text |  |
| `verified` | yes or no |  |

## `Contact`

A named person, or an open role with nobody named yet. For an open role, `relationship_status` is `ROLE_TO_FILL`.

| Field | Type | Notes |
|---|---|---|
| `company_id` | text | links to `companies` |
| `first_name` | text |  |
| `last_name` | text |  |
| `title` | text |  |
| `email` | text |  |
| `linkedin_url` | text |  |
| `seniority` | text |  |
| `influence_score` | number |  |
| `relationship_status` | text |  |
| `why_this_person` | text |  |
| `public_profile` | text |  |
| `public_email` | text |  |
| `priority` | text |  |
| `suggested_channel` | text |  |
| `opening_context` | text |  |
| `linkedin_intro` | text |  |
| `linkedin_sent` | text |  |
| `date_sent` | text |  |
| `accepted` | text |  |
| `followup_due` | text |  |
| `relationship_stage` | text |  |
| `next_best_action` | text |  |
| `notes` | text |  |
| `linkedin_status` | text |  |
| `source` | text |  |

## `Lead`

The fit score and stage for an account and, once known, a contact.

| Field | Type | Notes |
|---|---|---|
| `company_id` | text | links to `companies` |
| `contact_id` | text | links to `contacts` |
| `pipeline_stage` | text | see [WORKFLOW.md](WORKFLOW.md) |
| `fit_score` | integer | 0 to 100 |
| `fit_classification` | text | `HIGH`, `MEDIUM`, `LOW` |
| `score_reasoning` | text |  |
| `positive_signals` | JSON |  |
| `negative_signals` | JSON |  |
| `score_confidence` | number | share of scoring factors that had data, 0 to 1 |
| `linkedin_status` | text |  |
| `meeting_status` | text |  |
| `meeting_link` | text |  |
| `meeting_date` | text |  |
| `transcript_text` | text |  |
| `transcript_analysis` | JSON |  |
| `owner_id` | text | links to `users` |
| `last_interaction_at` | time |  |
| `next_action_at` | time |  |
| `updated_at` | time |  |

## `OutreachMessage`

One drafted or approved message.

| Field | Type | Notes |
|---|---|---|
| `lead_id` | text | links to `leads` |
| `contact_id` | text | links to `contacts` |
| `channel` | text | `LINKEDIN`, `EMAIL` |
| `subject` | text |  |
| `body_text` | text |  |
| `source_context` | JSON |  |
| `reasoning` | text |  |
| `approval_status` | text | same values as `Approval.status` |
| `sent_at` | time | when it was approved. Sending is simulated. |
| `provider_message_id` | text |  |

## `Approval`

One review decision. `entity_id` is the message, or the cadence it belongs to.

| Field | Type | Notes |
|---|---|---|
| `entity_type` | text | `OUTREACH`, `CADENCE_OUTREACH` |
| `entity_id` | text |  |
| `action_type` | text | `SEND_LINKEDIN`, `SEND_EMAIL`, `BOOK_MEETING` |
| `draft_payload` | JSON |  |
| `risk_level` | text | `MEDIUM`, `HIGH` |
| `status` | text | `PENDING`, `APPROVED`, `REJECTED`, `EXPIRED` |
| `requested_by_agent` | text |  |
| `approved_by_user_id` | text | who decided, for rejections too |
| `approved_at` | time | when it was decided |
| `rejection_reason` | text |  |
| `audit_changes` | JSON | the draft before and after an edit |

## `CadenceWorkflow`

One cadence.

| Field | Type | Notes |
|---|---|---|
| `company_id` | text | links to `companies` |
| `contact_id` | text | links to `contacts` |
| `title` | text |  |
| `status` | text | `ACTIVE`, `WAITING_APPROVAL`, `PAUSED`, `COMPLETED` |
| `current_step_index` | integer |  |
| `total_steps` | integer |  |
| `steps_config` | JSON |  |
| `execution_history` | JSON |  |
| `next_run_at` | time | the planned date. Nothing starts the step automatically. |
| `last_run_at` | time |  |
| `retry_count` | integer |  |
| `max_retries` | integer |  |
| `updated_at` | time |  |

## `Meeting`

A proposed or arranged meeting.

| Field | Type | Notes |
|---|---|---|
| `lead_id` | text | links to `leads` |
| `title` | text |  |
| `description` | text |  |
| `proposed_slots` | JSON | placeholders, because no calendar is connected |
| `selected_slot` | text |  |
| `status` | text | `PROPOSED`, `SCHEDULED`, `ANALYZED` |
| `calendar_provider` | text |  |
| `provider_event_id` | text |  |
| `meeting_link` | text |  |
| `meeting_date` | text |  |
| `transcript_text` | text |  |
| `transcript_analysis` | JSON |  |
| `booked_at` | time |  |

## `WorkbookImport`

One import.

| Field | Type | Notes |
|---|---|---|
| `filename` | text |  |
| `sheet_names` | JSON |  |
| `rows_processed` | integer |  |
| `companies_imported` | integer |  |
| `contacts_imported` | integer |  |
| `projects_imported` | integer |  |
| `status` | text |  |
| `warnings` | JSON |  |
| `errors` | JSON |  |

## `AuditLog`

One recorded action.

| Field | Type | Notes |
|---|---|---|
| `user_id` | text |  |
| `action` | text |  |
| `resource_type` | text |  |
| `resource_id` | text |  |
| `details` | JSON |  |
| `ip_address` | text |  |
| `timestamp` | time |  |
