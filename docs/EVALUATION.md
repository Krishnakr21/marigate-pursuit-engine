# Evaluation

`POST /api/v1/eval/run`, or the **Evaluation** page, runs the real research, scoring and outreach agents on the sample
accounts in `app/evaluation/dataset.py` and compares the output with what those accounts say.

| Result | Meaning |
|---|---|
| `lead_quality_score` | Accounts whose fit rating matches the expected one |
| `research_factuality_score` | Fields and projects in the brief that match the account data |
| `hallucination_rate` | Briefs and drafts with a figure or claim that is not in the account data |
| `outreach_quality_score` | Draft checks passed: right name, company named, asks a question, length, no placeholders, held for approval |
| `approval_rate`, `meeting_conversion` | Counted from your workspace, not from the samples |
| `agent_latency_ms` | Average time per agent in this run |

A value is `null` when there was nothing to measure. `overall_system_rating` is `CHECKS_PASSED` only if every fit rating
is right, no unsupported claim is found, at least 95% of facts match and at least 80% of draft checks pass. `findings`
lists each failure.

Check `ai_mode` before reading the numbers. In `offline` mode they describe the built-in templates, not a language
model. The sample set is small, so treat it as a regression check and not as proof of quality.
