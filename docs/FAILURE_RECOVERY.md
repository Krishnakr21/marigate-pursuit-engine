# Failure recovery

- **The language model fails.** Rate limits and server errors are retried. After that the agent uses its template,
  sets `generated_by` to `template`, `workbook` or `offline`, and adds a warning that the reviewer sees. Nothing is made up to fill the gap.
- **The model states something not on file.** In a brief, the model's text is discarded and the template is used. In a
  draft, the text is kept, flagged with a warning and marked high risk.
- **A pursuit fails part way.** Results are stored at the end of a run, so a failed or stopped run leaves nothing behind.
- **An import fails.** The whole workbook is rolled back.
- **An approval cannot be delivered**, for example an email without an address. The request returns 400 and the draft
  stays pending.
- **The database is unavailable at startup.** The backend stops instead of running without one.
- **An event handler fails.** The event bus retries three times with increasing delays, then keeps the event in
  `dead_letter_queue`.
