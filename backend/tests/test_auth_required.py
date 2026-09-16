"""Nothing but the health check, the banner and the login itself works without signing in."""
import asyncio

import pytest
from jose import jwt

from app.core.config import DEV_JWT_SECRET, Settings, settings
from app.core.security import create_access_token, hash_password
from app.domain.models.models import Tenant, User
from app.main import app

PUBLIC = {"/", "/health", "/api/v1/auth/login"}


def _all_routes() -> list[tuple[str, str]]:
    # Read from the schema so that every documented route is covered, however it was mounted.
    return [
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        for method in operations
        if path not in PUBLIC
    ]


@pytest.mark.asyncio
async def test_every_route_refuses_a_request_without_a_token(client, db_session):
    routes = _all_routes()
    assert len(routes) > 25, "route discovery is broken"
    open_routes = []
    for method, path in routes:
        try:
            res = await asyncio.wait_for(client.request(method, path.replace("{", "").replace("}", "")), timeout=5)
            answer = res.status_code
        except TimeoutError:
            answer = "stream opened"  # an event stream that let the caller in never ends
        if answer != 401:
            open_routes.append((method, path, answer))
    assert open_routes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("missing", ["sub", "email", "role", "tenant_id"])
async def test_token_without_an_identity_claim_is_refused(client, db_session, missing):
    claims = {"sub": "u1", "email": "a@b.example", "role": "ADMIN", "tenant_id": "tenant_marigate_default"}
    del claims[missing]
    token = create_access_token(claims)
    res = await client.get("/api/v1/accounts", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_token_signed_with_another_key_is_refused(client, db_session):
    token = jwt.encode(
        {"sub": "u1", "email": "a@b.example", "role": "ADMIN", "tenant_id": "tenant_marigate_default"},
        "some-other-secret-that-is-long-enough", algorithm=settings.JWT_ALGORITHM,
    )
    res = await client.get("/api/v1/accounts", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


async def _add_user(db, active: bool) -> None:
    db.add(Tenant(id="tenant_marigate_default", name="Marigate"))
    await db.flush()
    db.add(User(
        id="usr_1", tenant_id="tenant_marigate_default", email="sam@marigate.example", full_name="Sam Example",
        hashed_password=hash_password("correct horse"), role="SALES_REP", is_active=active,
    ))
    await db.commit()


@pytest.mark.asyncio
async def test_login_gives_a_token_that_works(client, db_session):
    await _add_user(db_session, active=True)
    res = await client.post(
        "/api/v1/auth/login", json={"email": "sam@marigate.example", "password": "correct horse"}
    )
    assert res.status_code == 200
    assert res.json()["full_name"] == "Sam Example"
    token = res.json()["access_token"]
    assert (await client.get("/api/v1/accounts", headers={"Authorization": f"Bearer {token}"})).status_code == 200


@pytest.mark.asyncio
async def test_disabled_user_cannot_log_in(client, db_session):
    await _add_user(db_session, active=False)
    res = await client.post(
        "/api/v1/auth/login", json={"email": "sam@marigate.example", "password": "correct horse"}
    )
    assert res.status_code == 401


def test_production_refuses_the_published_credentials():
    with pytest.raises(RuntimeError, match="JWT_SECRET.*SEED_USER_PASSWORD"):
        Settings(
            ENVIRONMENT="production", JWT_SECRET=DEV_JWT_SECRET, SEED_USER_PASSWORD="password123"
        ).assert_safe_for_production()
    Settings(
        ENVIRONMENT="production", JWT_SECRET="x" * 40, SEED_USER_PASSWORD="a-new-password"
    ).assert_safe_for_production()
