"""
Contacts API — Integration Tests
Covers: list contacts, empty-state, search/filter, tenant isolation,
        contact schema completeness, unauthenticated access.
"""
import pytest

from app.domain.models.models import Company, Contact, Tenant


async def _seed_contacts(db, tenant_id: str, company_id: str, n: int = 5):
    contacts = []
    for i in range(n):
        c = Contact(
            tenant_id=tenant_id,
            company_id=company_id,
            first_name=f"First{i}",
            last_name=f"Last{i}",
            title=f"VP Level {i}",
            seniority="VP",
            priority="HIGH" if i == 0 else "MEDIUM",
            linkedin_status="NOT_STARTED",
            why_this_person=f"Key decision maker {i}",
        )
        db.add(c)
        contacts.append(c)
    await db.commit()
    return contacts


@pytest.mark.asyncio
async def test_contacts_list_empty(client, db_session, auth_headers):
    """No contacts loaded → empty list response."""
    tenant = Tenant(id="tenant_marigate_default", name="Marigate")
    db_session.add(tenant)
    await db_session.commit()

    res = await client.get("/api/v1/contacts", headers=auth_headers)
    assert res.status_code == 200
    assert res.json() == []


@pytest.mark.asyncio
async def test_contacts_list_returns_all_contacts(client, db_session, auth_headers):
    """List endpoint returns all contacts for the tenant."""
    tenant = Tenant(id="tenant_marigate_default", name="Marigate")
    co = Company(tenant_id="tenant_marigate_default", name="Main Co", pipeline_stage="TARGET")
    db_session.add_all([tenant, co])
    await db_session.commit()
    await db_session.refresh(co)

    await _seed_contacts(db_session, "tenant_marigate_default", co.id, n=8)

    res = await client.get("/api/v1/contacts", headers=auth_headers)
    assert res.status_code == 200
    assert len(res.json()) == 8


@pytest.mark.asyncio
async def test_contact_schema_fields_present(client, db_session, auth_headers):
    """Each contact must carry required schema fields in the response."""
    tenant = Tenant(id="tenant_marigate_default", name="Marigate")
    co = Company(tenant_id="tenant_marigate_default", name="Schema Co", pipeline_stage="TARGET")
    db_session.add_all([tenant, co])
    await db_session.commit()
    await db_session.refresh(co)

    await _seed_contacts(db_session, "tenant_marigate_default", co.id, n=1)

    res = await client.get("/api/v1/contacts", headers=auth_headers)
    assert res.status_code == 200
    contact = res.json()[0]

    required_fields = [
        "id", "first_name", "last_name", "title", "seniority",
        "linkedin_status", "priority", "why_this_person"
    ]
    for field in required_fields:
        assert field in contact, f"Missing field: {field}"


@pytest.mark.asyncio
async def test_contacts_tenant_isolation(client, db_session):
    """Tenant A must not see Tenant B's contacts."""
    from app.core.security import create_access_token

    t_a = Tenant(id="t_c_a", name="A")
    t_b = Tenant(id="t_c_b", name="B")
    co_a = Company(tenant_id="t_c_a", name="Co A", pipeline_stage="TARGET")
    co_b = Company(tenant_id="t_c_b", name="Co B", pipeline_stage="TARGET")
    db_session.add_all([t_a, t_b, co_a, co_b])
    await db_session.commit()
    await db_session.refresh(co_a)
    await db_session.refresh(co_b)

    db_session.add(Contact(
        tenant_id="t_c_a", company_id=co_a.id,
        first_name="Alice", last_name="A", title="VP"
    ))
    db_session.add(Contact(
        tenant_id="t_c_b", company_id=co_b.id,
        first_name="Bob", last_name="B", title="CTO"
    ))
    await db_session.commit()

    token_a = create_access_token({
        "sub": "ua", "email": "a@a.com", "role": "SALES_REP", "tenant_id": "t_c_a"
    })
    res = await client.get(
        "/api/v1/contacts", headers={"Authorization": f"Bearer {token_a}"}
    )
    assert res.status_code == 200
    names = [f"{c['first_name']} {c['last_name']}" for c in res.json()]
    assert "Alice A" in names
    assert "Bob B" not in names


@pytest.mark.asyncio
async def test_contacts_requires_auth(client, db_session):
    """No JWT, no data."""
    tenant = Tenant(id="tenant_marigate_default", name="Marigate")
    db_session.add(tenant)
    await db_session.commit()
    res = await client.get("/api/v1/contacts")
    assert res.status_code == 401


NEW_PERSON = {
    "first_name": "Priya", "last_name": "Example", "title": "Director of Construction",
    "linkedin_url": "https://www.linkedin.com/in/example-priya",
}


@pytest.mark.asyncio
async def test_typed_in_company_reaches_a_draft_once_a_contact_is_added(client, account, auth_headers):
    pursue = {"company_name": "Acme Global"}
    first = (await client.post("/api/v1/accounts/pursue", json=pursue, headers=auth_headers)).json()
    assert first["status"] == "NEEDS_CONTACT"

    added = await client.post(
        "/api/v1/contacts", json={**NEW_PERSON, "company_id": first["company_id"]}, headers=auth_headers
    )
    assert added.status_code == 201
    assert added.json()["seniority"] == "Director" and added.json()["source"] == "Added by hand"

    second = (await client.post("/api/v1/accounts/pursue", json=pursue, headers=auth_headers)).json()
    assert second["status"] == "APPROVAL_REQUIRED" and second["company_id"] == first["company_id"]
    draft = second["approval_required"]["draft_payload"]
    assert draft["recipient_name"] == "Priya Example" and draft["body_text"].startswith("Hi Priya,")

    actions = [log["action"] for log in (await client.get("/api/v1/audit-logs", headers=auth_headers)).json()]
    assert "ACCOUNT_CREATED" in actions and "CONTACT_CREATED" in actions


@pytest.mark.asyncio
async def test_contacts_can_be_listed_for_one_account(client, account, auth_headers):
    listed = (await client.get("/api/v1/contacts", params={"company_id": account.id}, headers=auth_headers)).json()
    assert [c["id"] for c in listed] == ["cont_jordan"]
    assert (await client.get("/api/v1/contacts", params={"company_id": "other"}, headers=auth_headers)).json() == []


@pytest.mark.asyncio
@pytest.mark.parametrize("changes,status", [
    ({"first_name": "jordan", "last_name": " Sample"}, 409),  # the same person
    ({"email": "Jordan@example.com"}, 409),  # the same address
    ({"company_id": "comp_elsewhere"}, 404),
    ({"first_name": " "}, 422),
    ({"title": ""}, 422),
    ({"email": "not-an-address"}, 422),
    ({"linkedin_url": "javascript:alert(1)//linkedin.com/in/x"}, 422),
    ({"linkedin_url": "https://evil.example/linkedin.com/in/x"}, 422),
])
async def test_contact_that_cannot_be_added(client, db_session, account, auth_headers, changes, status):
    db_session.add(Tenant(id="tenant_elsewhere", name="Elsewhere"))
    await db_session.flush()
    db_session.add(Company(id="comp_elsewhere", tenant_id="tenant_elsewhere", name="Not Yours"))
    await db_session.commit()
    res = await client.post(
        "/api/v1/contacts", json={**NEW_PERSON, "company_id": account.id, **changes}, headers=auth_headers
    )
    assert res.status_code == status
    assert len((await client.get("/api/v1/contacts", headers=auth_headers)).json()) == 1
