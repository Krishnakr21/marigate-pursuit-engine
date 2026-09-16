import pytest
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.database import Base
from app.main import run_auto_migrations


@pytest.mark.asyncio
async def test_migrations_add_only_missing_columns():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text("ALTER TABLE contacts DROP COLUMN why_this_person"))
        await run_auto_migrations(conn)
        await run_auto_migrations(conn)  # a second start changes nothing
        columns = await conn.run_sync(lambda c: {col["name"] for col in inspect(c).get_columns("contacts")})
    await engine.dispose()
    assert "why_this_person" in columns
