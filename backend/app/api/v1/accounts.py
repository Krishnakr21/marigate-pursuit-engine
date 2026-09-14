from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.facts import load_account_facts
from app.core.database import get_db
from app.core.security import UserContext, get_current_user
from app.domain.models.models import AuditLog, Company
from app.domain.schemas.schemas import CompanyPursueRequest, CompanyResponse
from app.workflows.pursuit import run_pursuit, supervisor

router = APIRouter(prefix="/accounts", tags=["Accounts & Companies"])


@router.get("", response_model=list[CompanyResponse])
async def list_accounts(
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    # Enforce tenant isolation with eager loading of projects and signals
    result = await db.execute(
        select(Company)
        .where(Company.tenant_id == user.tenant_id)
        .options(selectinload(Company.projects), selectinload(Company.signals))
    )
    companies = result.scalars().all()
    return companies


@router.get("/{account_id}", response_model=CompanyResponse)
async def get_account(
    account_id: str,
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    result = await db.execute(
        select(Company)
        .where(Company.id == account_id, Company.tenant_id == user.tenant_id)
        .options(selectinload(Company.projects), selectinload(Company.signals))
    )
    company = result.scalars().first()
    if not company:
        raise HTTPException(status_code=404, detail="Account not found")
    return company


@router.post("/{account_id}/research")
async def research_account(
    account_id: str,
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    result = await db.execute(
        select(Company).where(Company.id == account_id, Company.tenant_id == user.tenant_id)
    )
    company = result.scalars().first()
    if not company:
        raise HTTPException(status_code=404, detail="Account not found")

    research = await supervisor.research_agent.execute({
        "facts": await load_account_facts(db, company), "tenant_id": user.tenant_id
    })

    company.research_summary = research["research_summary"]
    company.research_confidence = research["confidence"]
    if company.pipeline_stage in ("IDENTIFIED", "TARGET"):
        company.pipeline_stage = "RESEARCHED"

    await db.commit()
    return research


@router.post("/pursue")
async def pursue_account(
    body: CompanyPursueRequest,
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    """
    Research, score and draft for one account, and queue the draft for approval.

    An unknown company name is added as a new account with nothing on file.
    """
    company = await find_or_create_account(db, user, body.company_id, body.company_name, body.domain)
    await db.commit()  # so a slow run does not hold the database
    return await run_pursuit(db, company, user)


def _tidy(name: str) -> str:
    return " ".join(name.split())


async def find_account(
    db: AsyncSession, user: UserContext, company_id: str | None, company_name: str | None
) -> Company | None:
    """Look an account up by id, or by name ignoring case and surrounding spaces."""
    query = select(Company).where(Company.tenant_id == user.tenant_id)
    if company_id:
        query = query.where(Company.id == company_id)
    elif company_name and company_name.strip():
        query = query.where(func.lower(Company.name) == _tidy(company_name).lower())
    else:
        return None
    return (await db.execute(query.order_by(Company.created_at))).scalars().first()


async def find_or_create_account(
    db: AsyncSession, user: UserContext, company_id: str | None, company_name: str | None, domain: str | None = None
) -> Company:
    """
    The account with this id or name. A name that is not on file becomes a new account with nothing
    on file. The caller commits.
    """
    company = await find_account(db, user, company_id, company_name)
    if company:
        return company
    if company_id:
        raise HTTPException(status_code=404, detail="Account not found")
    name = _tidy(company_name or "")
    if not name:
        raise HTTPException(status_code=400, detail="Give a company_id or a company_name")

    company = Company(tenant_id=user.tenant_id, name=name, domain=domain, pipeline_stage="TARGET")
    db.add(company)
    await db.flush()
    db.add(AuditLog(
        tenant_id=user.tenant_id,
        user_id=user.user_id,
        action="ACCOUNT_CREATED",
        resource_type="Company",
        resource_id=company.id,
        details={"name": name}
    ))
    return company
