import asyncio
import os

# Set before the app reads its settings, so a developer's own .env and API keys never reach the tests.
os.environ.update(ENVIRONMENT="test", LLM_PROVIDER="offline")

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.agents.init_agents import initialize_agents
from app.core.database import Base, get_db
from app.core.rate_limit import rate_limiter
from app.core.security import create_access_token
from app.domain.models.models import Company, CompanyProject, Contact, Tenant
from app.main import app

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

engine_test = create_async_engine(TEST_DATABASE_URL, echo=False)
TestingSessionLocal = async_sessionmaker(engine_test, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def db_session():
    async with engine_test.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestingSessionLocal() as session:
        yield session
        await session.rollback()

    async with engine_test.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client(db_session):
    initialize_agents()
    rate_limiter._history.clear()  # every test shares one client IP; do not count earlier tests

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def account(db_session):
    """An account with a project and one named contact on file."""
    company = Company(
        id="comp_harbor",
        tenant_id="tenant_marigate_default",
        name="Harbor Builders",
        industry="Construction",
        location="Tampa, FL",
        why_now_signal="Closed a construction loan for the marina district",
        lead_service="Cost Management / Project Controls",
        pipeline_stage="IDENTIFIED",
    )
    db_session.add(Tenant(id="tenant_marigate_default", name="Marigate"))
    await db_session.flush()
    db_session.add(company)
    await db_session.flush()
    db_session.add_all([
        CompanyProject(
            tenant_id="tenant_marigate_default", company_id=company.id,
            project_name="Marina District Phase 2", location="Tampa, FL",
            source_url="https://example.com/marina",
        ),
        Contact(
            id="cont_jordan", tenant_id="tenant_marigate_default", company_id=company.id,
            first_name="Jordan", last_name="Sample", title="Vice President, Construction",
            email="jordan@example.com",
        ),
    ])
    await db_session.commit()
    return company


@pytest.fixture
def auth_headers():
    """Admin JWT headers for tests."""
    token = create_access_token({
        "sub": "usr_admin_001",
        "email": "admin@marigate.example",
        "role": "ADMIN",
        "tenant_id": "tenant_marigate_default"
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def sales_rep_headers():
    """Sales Rep JWT headers (limited permissions)."""
    token = create_access_token({
        "sub": "usr_rep_001",
        "email": "rep@marigate.example",
        "role": "SALES_REP",
        "tenant_id": "tenant_marigate_default"
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def reviewer_headers():
    """Reviewer JWT headers."""
    token = create_access_token({
        "sub": "usr_reviewer_001",
        "email": "reviewer@marigate.example",
        "role": "REVIEWER",
        "tenant_id": "tenant_marigate_default"
    })
    return {"Authorization": f"Bearer {token}"}
