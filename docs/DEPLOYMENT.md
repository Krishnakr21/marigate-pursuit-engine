# Deployment

## Docker Compose

```bash
cp .env.example .env     # then edit it
docker compose up --build -d
```

This starts PostgreSQL, Redis, the backend on port 8000 and the frontend on port 3000. Both ports are open on this
machine only. PostgreSQL and Redis can only be reached by the other containers. `docker compose down` keeps the
database, and `docker compose down -v` deletes it.

Add `--wait` to return only when every service answers.

## Before other people can reach it

1. Set these in `.env`. The backend refuses to start in production without the first two.

   ```bash
   ENVIRONMENT=production
   JWT_SECRET=...            # openssl rand -hex 32
   SEED_USER_PASSWORD=...    # only used when the database is first created
   POSTGRES_PASSWORD=...     # letters and digits, before the first start
   CORS_ORIGINS=["https://app.example.com"]
   NEXT_PUBLIC_API_URL=https://api.example.com/api/v1
   ```

2. Put a reverse proxy with HTTPS in front of both ports. Login tokens must not travel over plain HTTP.
3. Behind a proxy, start uvicorn with `--proxy-headers --forwarded-allow-ips=<proxy address>`. Otherwise every visitor
   shares one rate limit.
4. Run one backend process. Live events and the rate limit are kept in memory.

`NEXT_PUBLIC_API_URL` is written into the frontend when it is built. Rebuild the frontend image after changing it.

If the database already has the starter users, changing `SEED_USER_PASSWORD` does not change their passwords.

## Settings

[`.env.example`](../.env.example) lists every setting with a short explanation.
