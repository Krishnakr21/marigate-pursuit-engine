from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.facts import seniority_from_title
from app.core.database import get_db
from app.core.security import UserContext, get_current_user
from app.domain.models.models import AuditLog, Company, Contact
from app.domain.schemas.schemas import ContactCreateRequest, ContactSchema
from app.excel.importer import match_key

router = APIRouter(prefix="/contacts", tags=["Named Contacts"])


@router.get("", response_model=list[ContactSchema])
async def list_contacts(
    company_id: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    """Named people and open roles, for the whole workspace or for one account."""
    query = select(Contact).where(Contact.tenant_id == user.tenant_id)
    if company_id:
        query = query.where(Contact.company_id == company_id)
    return (await db.execute(query)).scalars().all()


@router.post("", response_model=ContactSchema, status_code=201)
async def create_contact(
    body: ContactCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    """Add a person to an account. People are matched the way the workbook import matches them."""
    company = await db.get(Company, body.company_id)
    if not company or company.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Account not found")

    name = f"{body.first_name} {body.last_name}"
    people = (await db.execute(select(Contact).where(Contact.company_id == company.id))).scalars().all()
    for person in people:
        if match_key(f"{person.first_name} {person.last_name}") == match_key(name):
            raise HTTPException(status_code=409, detail=f"{name} is already on file for {company.name}")
        if body.email and match_key(person.email) == match_key(body.email):
            raise HTTPException(status_code=409, detail=f"{body.email} is already on file for {company.name}")

    contact = Contact(
        tenant_id=user.tenant_id,
        company_id=company.id,
        first_name=body.first_name,
        last_name=body.last_name,
        title=body.title,
        email=body.email,
        public_email=body.email,
        linkedin_url=body.linkedin_url,
        public_profile=body.linkedin_url,
        seniority=seniority_from_title(body.title),
        relationship_status="NEW",
        linkedin_status="NOT_STARTED",
        source="Added by hand",
    )
    db.add(contact)
    await db.flush()
    db.add(AuditLog(
        tenant_id=user.tenant_id,
        user_id=user.user_id,
        action="CONTACT_CREATED",
        resource_type="Contact",
        resource_id=contact.id,
        details={"company_name": company.name, "title": body.title}
    ))
    await db.commit()
    return contact


@router.get("/{contact_id}", response_model=ContactSchema)
async def get_contact(
    contact_id: str,
    db: AsyncSession = Depends(get_db),
    user: UserContext = Depends(get_current_user)
):
    result = await db.execute(
        select(Contact).where(Contact.id == contact_id, Contact.tenant_id == user.tenant_id)
    )
    contact = result.scalars().first()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    return contact
