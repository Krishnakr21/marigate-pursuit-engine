"""The request limit, as a browser on another origin sees it."""
import pytest

from app.core.rate_limit import rate_limiter

ORIGIN = "http://localhost:3000"


@pytest.mark.asyncio
async def test_preflight_requests_do_not_use_up_the_limit(client):
    headers = {
        "Origin": ORIGIN,
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    }
    for _ in range(rate_limiter.requests_per_minute + 5):
        res = await client.options("/api/v1/accounts", headers=headers)
        assert res.status_code == 200
    assert (await client.get("/api/v1/accounts")).status_code == 401  # not 429


@pytest.mark.asyncio
async def test_browser_can_read_the_limit_message(client, monkeypatch):
    monkeypatch.setattr(rate_limiter, "requests_per_minute", 0)
    res = await client.get("/api/v1/accounts", headers={"Origin": ORIGIN})
    assert res.status_code == 429
    assert res.headers["access-control-allow-origin"] == ORIGIN
    assert "Rate limit exceeded" in res.json()["detail"]
