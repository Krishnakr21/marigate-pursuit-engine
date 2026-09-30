# Security

## Login

- Every endpoint under `/api/v1` needs a signed token, except login. A request without one gets a 401.
- Tokens use HS256, last 24 hours and carry the user, role and tenant. They cannot be revoked early.
- A change to a user's role takes effect at their next login.
- Passwords are hashed with Argon2.
- With `ENVIRONMENT=production` the app refuses to start on the default `JWT_SECRET` or starter password
  ([DEPLOYMENT.md](DEPLOYMENT.md)).

**Change the starter password.** Outside production, the starter accounts use `password123`, which is public. Set
`SEED_USER_PASSWORD` before the first start.

## Roles

| Action | ADMIN | SALES_MANAGER | REVIEWER | SALES_REP |
|---|:---:|:---:|:---:|:---:|
| View data, add accounts and contacts, run pursuits and cadences, import and export, run the evaluation | Yes | Yes | Yes | Yes |
| Approve or reject a draft | Yes | Yes | Yes | No |
| Add knowledge documents | Yes | No | No | No |

## Tenants

The tenant comes from the token, never from the request. A record that belongs to another tenant returns a 404.
`tests/test_rbac_tenancy.py` and `tests/test_auth_required.py` cover this.

## Limits and known weak points

- 120 requests a minute per IP address, counted in memory. There is no separate limit on login attempts.
- The browser keeps the token in local storage, so a script injected into the page could read it.
- There is no HTTPS in the Docker setup. Put a reverse proxy in front before exposing it.
- The audit log is not tamper-proof ([AUDIT_LOGGING.md](AUDIT_LOGGING.md)).
- With a language model connected, account and contact details and matching playbook notes are sent to that
  provider.
