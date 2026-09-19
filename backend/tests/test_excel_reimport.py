"""Importing a workbook twice adds nothing, and an import never makes values up."""
import io

import pandas as pd
import pytest
from sqlalchemy import func, select

from app.domain.models.models import Company, CompanyProject, Contact, Lead, Tenant
from app.excel.exporter import excel_exporter
from app.excel.importer import OPEN_ROLE, excel_importer

TENANT = "tenant_marigate_default"


def _workbook(**sheets) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for name, rows in sheets.items():
            pd.DataFrame(rows).to_excel(writer, sheet_name=name.replace("_", " "), index=False)
    return buf.getvalue()


def _sample(**changes) -> bytes:
    sheets = {
        "Master_Pipeline": [
            {"Company": "Harbor Builders", "Sector": "Construction", "Why Now": "New marina loan"},
            {"Company": "Valley Health", "Sector": "Healthcare", "Why Now": None},
        ],
        "Named_Contacts": [
            {"Company": "Harbor Builders", "Contact": "Jordan Sample", "Title": "VP Construction",
             "Public Profile / Source": "https://example.com/team", "Public Email": None,
             "LinkedIn Intro (<300)": "Hi Jordan, hello."},
            {"Company": "Valley Health", "Contact": "Riley Placeholder", "Title": "Director", "Public Email": "riley@example.com",
             "Public Profile / Source": "https://www.linkedin.com/in/riley", "LinkedIn Intro (<300)": None},
        ],
        "Role_Coverage": [
            {"Company": "Harbor Builders", "Target Role": "Chief Strategy Officer", "Influence": "High", "Named?": "No"},
            {"Company": "Harbor Builders", "Target Role": "VP Facilities", "Influence": "High", "Named?": "No"},
        ],
        "Active_Projects": [
            {"Company": "Harbor Builders", "Project / Program": "Marina Phase 2", "Stage": "Planned",
             "Source": "https://example.com/marina"},
        ],
    }
    return _workbook(**{**sheets, **changes})


@pytest.fixture
async def tenant(db_session):
    db_session.add(Tenant(id=TENANT, name="Marigate"))
    await db_session.commit()


async def _import(db, data):
    return await excel_importer.import_data(db, data, TENANT)


async def _counts(db):
    return [(await db.execute(select(func.count(m.id)))).scalar() for m in (Company, Contact, CompanyProject, Lead)]


@pytest.mark.asyncio
async def test_second_import_adds_nothing(db_session, tenant):
    first = await _import(db_session, _sample())
    assert (first["imported_companies"], first["imported_contacts"], first["imported_open_roles"],
            first["imported_projects"]) == (2, 2, 2, 1)
    assert await _counts(db_session) == [2, 4, 1, 2]

    second = await _import(db_session, _sample())
    assert (second["imported_companies"], second["imported_contacts"], second["imported_open_roles"],
            second["imported_projects"]) == (0, 0, 0, 0)
    assert second["already_on_file"] == {"companies": 2, "contacts": 2, "open_roles": 2, "projects": 1}
    assert await _counts(db_session) == [2, 4, 1, 2]


@pytest.mark.asyncio
async def test_same_person_with_different_case_spacing_or_name_is_matched(db_session, tenant):
    await _import(db_session, _sample())
    result = await _import(db_session, _sample(
        Master_Pipeline=[{"Company": " harbor  BUILDERS "}],
        Named_Contacts=[
            {"Company": "HARBOR BUILDERS", "Contact": "jordan  sample", "Title": "VP"},
            {"Company": "Valley Health", "Contact": "R. Placeholder", "Title": "Director", "Public Email": "RILEY@example.com"},
        ],
    ))
    assert result["imported_companies"] == 0 and result["imported_contacts"] == 0


@pytest.mark.asyncio
async def test_reimport_fills_gaps_but_keeps_existing_values(db_session, tenant):
    await _import(db_session, _sample())
    result = await _import(db_session, _sample(Master_Pipeline=[
        {"Company": "Harbor Builders", "Sector": "Something else", "Why Now": "Changed"},
        {"Company": "Valley Health", "Sector": "Healthcare", "Why Now": "New pavilion"},
    ]))
    harbor, valley = (await db_session.execute(select(Company).order_by(Company.name))).scalars().all()
    assert (harbor.sector, harbor.why_now_signal) == ("Construction", "New marina loan")
    assert valley.why_now_signal == "New pavilion"
    assert result["filled_in"] == 1


@pytest.mark.asyncio
async def test_same_name_at_two_companies_is_two_people(db_session, tenant):
    result = await _import(db_session, _sample(Named_Contacts=[
        {"Company": "Harbor Builders", "Contact": "Alex Kim", "Title": "VP"},
        {"Company": "Valley Health", "Contact": "Alex Kim", "Title": "VP"},
    ]))
    assert result["imported_contacts"] == 2


@pytest.mark.asyncio
async def test_missing_values_stay_empty(db_session, tenant):
    """The original guessed emails, domains, a why-now signal and a score of 85."""
    await _import(db_session, _workbook(
        Master_Pipeline=[{"Company": "Blank Co"}], Named_Contacts=[{"Company": "Blank Co", "Contact": "Cher"}],
    ))
    company = (await db_session.execute(select(Company))).scalars().one()
    for field in ("domain", "industry", "sector", "priority", "location", "why_now_signal", "recommended_service",
                  "recommended_next_action", "company_source"):
        assert getattr(company, field) is None, field
    contact = (await db_session.execute(select(Contact))).scalars().one()
    assert (contact.first_name, contact.last_name, contact.email, contact.linkedin_url) == ("Cher", "", None, None)
    lead = (await db_session.execute(select(Lead))).scalars().one()
    assert (lead.fit_score, lead.fit_classification, lead.score_confidence) == (0, "LOW", 0)


@pytest.mark.asyncio
async def test_columns_are_not_mixed_up(db_session, tenant):
    await _import(db_session, _sample())
    jordan, riley = (await db_session.execute(
        select(Contact).where(Contact.first_name != OPEN_ROLE).order_by(Contact.first_name)
    )).scalars().all()
    # A company page is not a LinkedIn profile, and the intro text is not a URL.
    assert (jordan.linkedin_url, jordan.public_profile) == (None, "https://example.com/team")
    assert riley.linkedin_url == "https://www.linkedin.com/in/riley"


@pytest.mark.asyncio
async def test_open_roles_are_never_messaged(client, db_session, tenant, auth_headers):
    await _import(db_session, _sample(Named_Contacts=[{"Company": "Valley Health", "Contact": "Riley P", "Title": "VP"}]))
    body = (await client.post(
        "/api/v1/accounts/pursue", json={"company_name": "Harbor Builders"}, headers=auth_headers
    )).json()
    assert body["status"] == "NEEDS_CONTACT" and body["discovered_contacts"] == []


@pytest.mark.asyncio
async def test_rows_that_cannot_be_placed_are_reported(db_session, tenant):
    result = await _import(db_session, _sample(Active_Projects=[
        {"Company": "Not An Account", "Project / Program": "Tower A"},
        {"Company": "Not An Account", "Project / Program": "Tower B"},
    ]))
    assert result["imported_projects"] == 0
    assert "2 project row(s)" in result["warnings"][0] and "Not An Account (2)" in result["warnings"][0]


@pytest.mark.asyncio
async def test_planning_sheet_does_not_create_accounts(db_session, tenant):
    data = _sample(**{"30-Day_Sprint": [
        {"Week": 1, "Objective": "Go", "Account Focus": "Harbor Builders, Valley Health and others", "Owner": "Sam"}
    ]})
    assert (await _import(db_session, data))["imported_companies"] == 2


@pytest.mark.asyncio
async def test_importing_an_export_adds_nothing(db_session, tenant):
    await _import(db_session, _sample())
    exported = await excel_exporter.export_pipeline(db_session, TENANT)
    result = await _import(db_session, exported)
    assert (result["imported_companies"], result["imported_contacts"], result["imported_open_roles"]) == (0, 0, 0)
    assert result["filled_in"] == 0


@pytest.mark.asyncio
async def test_failed_import_leaves_nothing_behind(client, db_session, tenant, auth_headers, monkeypatch):
    async def broken(*_):
        raise RuntimeError("bad sheet")

    monkeypatch.setattr("app.excel.importer._ImportRun.add_projects", broken)
    res = await client.post(
        "/api/v1/excel/import", files={"file": ("book.xlsx", _sample())}, headers=auth_headers
    )
    assert res.status_code == 400
    assert await _counts(db_session) == [0, 0, 0, 0]
