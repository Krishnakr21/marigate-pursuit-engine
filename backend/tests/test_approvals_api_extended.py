"""
Approvals API Extended Tests
Covers value error handling on approve/reject.
"""
import pytest

from app.domain.models.models import Tenant


@pytest.mark.asyncio
async def test_approve_non_existent_returns_400(client, db_session, auth_headers):
    tenant = Tenant(id="tenant_marigate_default", name="Marigate")
    db_session.add(tenant)
    await db_session.commit()

    res = await client.post("/api/v1/approvals/invalid_appr_id/approve", json={}, headers=auth_headers)
    assert res.status_code == 400
    assert "not found" in res.json()["detail"]


@pytest.mark.asyncio
async def test_reject_non_existent_returns_400(client, db_session, auth_headers):
    tenant = Tenant(id="tenant_marigate_default", name="Marigate")
    db_session.add(tenant)
    await db_session.commit()

    res = await client.post("/api/v1/approvals/invalid_appr_id/reject", json={"rejection_reason": "No"}, headers=auth_headers)
    assert res.status_code == 400
    assert "not found" in res.json()["detail"]
