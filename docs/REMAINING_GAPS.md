# Remaining gaps

What the app does not do, as of December 2026.

## Not connected

| Area | Today | To make it real |
|---|---|---|
| Email, LinkedIn, calendar | Simulated. An approved message is marked delivered and goes nowhere. | Replace the providers in `app/integrations/` |
| Web research | None. Briefs use imported records only. | Add a search source that returns links, and keep unsourced claims out of the brief |
| Replies | Nothing records them, so the response rate stays empty. | Read them from a mailbox, or add a way to mark a contact as replied |
| Cadence timing | Steps have planned dates, but a person starts each one. | A scheduled job that runs due steps |

## Not tested

- Language models. The provider code is covered with simulated replies. No request has been made with a real API key.
- The Docker images on an Intel machine. They were built and run on an ARM Mac. Every Python package also has a wheel
  for Intel Linux.

## Missing features

- No screen to edit an account or contact, or to add a project. You can add a company by name and add a contact to it.
- No screen for playbook documents. Add them through the API.
- No screen to manage users, change a password or reset one.
- Login tokens last 24 hours and cannot be revoked. The browser keeps the token in local storage.

## Limits of the current design

- The frontend uses Next.js 14.2, which `npm audit` reports as having critical vulnerabilities. The fix is Next.js 16, a
  major upgrade. Upgrade before putting the app on the internet. The unused image endpoint is already turned off in
  `next.config.js`.
- The database schema is created and extended at startup (`app/main.py`). There are no migration files, so renaming or
  removing a column has to be done by hand.
- The rate limit (120 requests a minute per IP address) and live events are kept in memory, so they work with one
  backend process only.
- The audit log is an ordinary table. Anyone with database access can change it.
- The event bus and Redis memory are not used by any agent.
- The pages are laid out for a computer screen. On a phone the sidebar takes most of the width.
