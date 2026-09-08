"""
What the workspace actually knows about an account, and a check for text that goes beyond it.

Every agent works from an `AccountFacts` dictionary loaded from the database. Unknown values
stay None, so a gap in the data shows up as a gap instead of a plausible-looking guess.
"""
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models.models import Company, CompanyProject, Contact

# The workbook's "Role Coverage" sheet lists roles still to be filled, not people.
ROLE_PLACEHOLDER_STATUS = "ROLE_TO_FILL"

SENIORITY_RANK = {"C-Level": 0, "VP": 1, "Head": 2, "Director": 3, "Manager": 4}
PRIORITY_RANK = {"a+": 0, "in flight": 0, "a": 1, "high": 1, "b": 2, "medium": 2, "c": 3, "low": 3}

COMPANY_FIELDS = (
    "id", "name", "domain", "industry", "size", "location", "revenue", "priority",
    "active_upcoming_work", "why_now_signal", "lead_service", "recommended_service",
    "relationship_stage", "timing", "recommended_next_action", "company_source",
    "project_source", "notes",
)
CONTACT_FIELDS = (
    "id", "company_id", "first_name", "last_name", "title", "email", "linkedin_url", "seniority",
    "influence_score", "relationship_status", "source", "priority", "why_this_person",
    "suggested_channel", "opening_context", "linkedin_intro",
)
PROJECT_FIELDS = (
    "id", "project_name", "project_type", "budget", "timeframe", "location", "stage", "sector",
    "scale_context", "expected_completion", "description", "status", "source", "source_url",
)


def seniority_from_title(title: str | None) -> str | None:
    """Read seniority off a job title. None when the title does not say."""
    text = f" {(title or '').lower()} "
    if re.search(r"\bchief\b|\bc[etofi]o\b|\bcoo\b|\bcro\b|\bcmo\b|\bfounder\b|\bowner\b", text):
        return "C-Level"
    if re.search(r"\bvp\b|\b[aes]vp\b|\bvice[ -]president\b", text):
        return "VP"
    if re.search(r"\bpresident\b|\bmanaging (director|partner)\b|\bchair(man|woman|person)?\b", text):
        return "C-Level"
    if re.search(r"\bhead\b", text):
        return "Head"
    if re.search(r"\bdirector\b|\bpartner\b|\bprincipal\b", text):
        return "Director"
    if re.search(r"\bmanager\b|\blead\b", text):
        return "Manager"
    return None


def is_url(value: Any) -> bool:
    return isinstance(value, str) and value.strip().lower().startswith(("http://", "https://"))


def empty_facts(company_name: str, domain: str | None = None) -> dict[str, Any]:
    company = dict.fromkeys(COMPANY_FIELDS)
    company.update(name=company_name, domain=domain)
    return {"company": company, "projects": [], "contacts": []}


def _contact_order(contact: dict[str, Any]) -> tuple[int, int, str]:
    return (
        PRIORITY_RANK.get((contact.get("priority") or "").strip().lower(), 9),
        SENIORITY_RANK.get(contact.get("seniority") or "", 9),
        f"{contact.get('last_name')} {contact.get('first_name')}",
    )


async def load_account_facts(db: AsyncSession, company: Company) -> dict[str, Any]:
    """Collect everything on file for one company. Contacts are named people, best first."""
    projects = (
        await db.execute(
            select(CompanyProject)
            .where(CompanyProject.company_id == company.id)
            .order_by(CompanyProject.created_at, CompanyProject.id)
        )
    ).scalars().all()
    contacts = (
        await db.execute(
            select(Contact).where(
                Contact.company_id == company.id,
                Contact.relationship_status != ROLE_PLACEHOLDER_STATUS,
            )
        )
    ).scalars().all()

    contact_dicts = []
    for contact in contacts:
        item = {field: getattr(contact, field) for field in CONTACT_FIELDS}
        item["seniority"] = item["seniority"] or seniority_from_title(item["title"])
        contact_dicts.append(item)

    return {
        "company": {field: getattr(company, field) for field in COMPANY_FIELDS},
        "projects": [{field: getattr(p, field) for field in PROJECT_FIELDS} for p in projects],
        "contacts": sorted(contact_dicts, key=_contact_order),
    }


# ── Grounding check ──────────────────────────────────────────────────────────

_FIGURE = re.compile(r"[$€£]\s?\d[\d,.]*\s?(?:k|m|b|bn|million|billion)?\b|\d[\d,.]*\s?%|\b\d[\d,.]*\b", re.IGNORECASE)
_MEETING_LENGTH = re.compile(r"\b\d{1,3}[ -]?min(?:ute)?s?\b", re.IGNORECASE)
_FUNDING = re.compile(r"\bseries [a-h]\b|\bfunding round\b|\bIPO\b|\bacquisition\b", re.IGNORECASE)


def _normalise(text: str) -> str:
    return re.sub(r"[\s,]", "", text.lower()).strip(".")


def _flatten(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [text for key, item in value.items() if key not in ("id", "company_id") for text in _flatten(item)]
    if isinstance(value, (list, tuple)):
        return [text for item in value for text in _flatten(item)]
    return [] if value is None else [str(value)]


def find_unsupported_claims(text: str, facts: dict[str, Any]) -> list[str]:
    """
    Figures and funding events in `text` that appear nowhere in the account's facts.

    This is a narrow check on purpose: numbers, money, percentages and funding claims are the
    inventions that do the most damage in a sales message and can be checked exactly.
    """
    known_text = " ".join(_flatten(facts))
    known_figures = {_normalise(match) for match in _FIGURE.findall(known_text)}
    known_figures |= {str(len(items)) for items in facts.values() if isinstance(items, (list, tuple))}  # "3 projects"
    candidate = _MEETING_LENGTH.sub(" ", text or "")

    unsupported = [m for m in _FIGURE.findall(candidate) if _normalise(m) not in known_figures]
    unsupported += [m for m in _FUNDING.findall(candidate) if m.lower() not in known_text.lower()]
    return list(dict.fromkeys(item.strip() for item in unsupported))
