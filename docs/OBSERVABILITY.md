# Logs and metrics

- **Logs** go to standard output. Every agent run logs its start, finish, duration, correlation ID and tenant.
- **Request IDs:** every response has `X-Request-ID` and `X-Process-Time-Ms` headers. Send your own `X-Request-ID` to
  follow a request.
- **Agent counters:** `GET /api/v1/agents` returns runs, failures and the last duration since the backend started. Token
  and cost fields exist but are not filled in.
- **Audit log:** see [AUDIT_LOGGING.md](AUDIT_LOGGING.md).
- **Health:** `GET /health` needs no login.
