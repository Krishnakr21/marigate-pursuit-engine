import io
import logging
import re
from collections import Counter
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.facts import ROLE_PLACEHOLDER_STATUS, is_url, load_account_facts, seniority_from_title
from app.agents.lead_scoring.scoring import score_account
from app.domain.models.models import (
    Company,
    CompanyProject,
    Contact,
    Lead,
    WorkbookImport,
)

logger = logging.getLogger(__name__)


def find_header_row(excel_file: pd.ExcelFile, sheet_name: str) -> int:
    """
    Auto-detects the real header row index in sheets that have title/subtitle rows above data.
    Scans up to 10 rows looking for the first row that has 3+ non-null string cells
    and whose first cell is NOT a single merged title.
    Returns 0 if not found (standard header).
    """
    df_raw = pd.read_excel(excel_file, sheet_name=sheet_name, header=None, nrows=15)
    for i, row in df_raw.iterrows():
        non_null = [v for v in row.tolist() if pd.notnull(v) and str(v).strip()]
        if len(non_null) >= 3:
            # Check it looks like headers (mostly short strings, not paragraph text)
            short_vals = [v for v in non_null if len(str(v)) < 80]
            if len(short_vals) >= 3:
                return i
    return 0


def read_sheet_with_header(excel_file: pd.ExcelFile, sheet_name: str) -> pd.DataFrame:
    """Read sheet with auto-detected header row."""
    header_row = find_header_row(excel_file, sheet_name)
    df = pd.read_excel(excel_file, sheet_name=sheet_name, header=header_row)
    df = df.where(pd.notnull(df), None)
    # Drop rows where all values are None
    df = df.dropna(how='all')
    return df


OPEN_ROLE = "(Open role)"  # stands in for the name on a role nobody has been found for yet


def _header(col: Any) -> str:
    return str(col).strip().lower()


# Columns this app writes on export that describe its own state, not the account.
_OWN_COLUMNS = ("pipeline stage",)
_OWN_SUFFIXES = (" id", " score")


def find_column_val(row: pd.Series, keywords: list[str]) -> str | None:
    """
    First non-empty value in a column matching one of the keywords.

    A column named exactly like a keyword wins over one that only contains it. The app's own
    columns never match, so its exports import by "Company Name" and not "Company ID".
    """
    names = [kw.lower() for kw in keywords]
    columns = [
        col for col in row.index if _header(col) not in _OWN_COLUMNS and not _header(col).endswith(_OWN_SUFFIXES)
    ]
    exact = [col for name in names for col in columns if _header(col) == name]
    partial = [col for col in columns if any(name in _header(col) for name in names)]
    for col in [*exact, *partial]:
        val = row.get(col)
        if pd.notnull(val) and str(val).strip():
            return str(val).strip()
    return None


def match_key(*parts: str | None) -> tuple[str, ...]:
    """Compare names ignoring case, extra spaces and curly quotes."""
    return tuple(re.sub(r"\s+", " ", (part or "").replace("\u2019", "'")).strip().casefold() for part in parts)


def fill_blanks(record: Any, values: dict[str, Any]) -> bool:
    """Copy values into fields that are still empty. Never overwrites. True if anything changed."""
    changed = False
    for field, value in values.items():
        if value and not getattr(record, field):
            setattr(record, field, value)
            changed = True
    return changed


def _person_name(row: pd.Series) -> tuple[str, str] | None:
    first, last = find_column_val(row, ["first name"]), find_column_val(row, ["last name"])
    if first:
        return None if first == OPEN_ROLE else (first, last or "")
    full = find_column_val(row, ["contact", "contact name", "full name", "person"])
    if not full and "name" in [_header(col) for col in row.index]:
        full = find_column_val(row, ["name"])
    if not full:
        return None
    parts = full.split()
    return parts[0], " ".join(parts[1:])


class ExcelImporter:
    """
    Dynamic XLSX Ingestion Engine supporting flexible business workbooks,
    automatic header detection, configurable column mapping, and multi-tenant persistence.
    """

    def parse_workbook(self, file_bytes: bytes) -> dict[str, Any]:
        excel_file = pd.ExcelFile(io.BytesIO(file_bytes))
        sheet_names = excel_file.sheet_names

        parsed_sheets = {}
        for sheet in sheet_names:
            df = read_sheet_with_header(excel_file, sheet)
            real_cols = [str(c) for c in df.columns if not str(c).startswith('Unnamed')]

            # Clean sample rows to replace any remaining NaN/Inf values with None for JSON compliance
            sample_records = df.head(3).to_dict(orient="records")
            clean_samples = []
            for rec in sample_records:
                clean_rec = {}
                for k, v in rec.items():
                    if pd.isna(v):
                        clean_rec[str(k)] = None
                    else:
                        clean_rec[str(k)] = str(v) if isinstance(v, (float, int)) and not pd.isna(v) else v
                clean_samples.append(clean_rec)

            parsed_sheets[sheet] = {
                "columns": real_cols,
                "row_count": len(df),
                "sample_rows": clean_samples,
            }

        return {
            "sheets_found": sheet_names,
            "parsed_summary": parsed_sheets,
        }

    async def import_data(
        self, db: AsyncSession, file_bytes: bytes, tenant_id: str, filename: str = "uploaded_workbook.xlsx"
    ) -> dict[str, Any]:
        """
        Add what is new in the workbook.

        Importing the same workbook again adds nothing. An existing company, contact or project
        is matched by name, kept as it is, and only has its blank fields filled in. Values the
        workbook does not contain are left empty.
        """
        excel_file = pd.ExcelFile(io.BytesIO(file_bytes))
        import_rec = WorkbookImport(
            tenant_id=tenant_id,
            filename=filename,
            sheet_names=excel_file.sheet_names,
            rows_processed=0,
            status="PROCESSING",
        )
        db.add(import_rec)

        run = _ImportRun(db, tenant_id)
        await run.load_existing()

        sheets = {name: read_sheet_with_header(excel_file, name) for name in excel_file.sheet_names}
        sheets = {name: df for name, df in sheets.items() if not df.empty}
        import_rec.rows_processed = sum(len(df) for df in sheets.values())

        # Accounts first, so contacts and projects find them whatever the sheet order.
        for keywords, handler in (
            (("master", "pipeline", "profile", "company", "pursuit"), run.add_companies),
            (("contact", "role", "coverage", "people"), run.add_contacts),
            (("project", "program", "active"), run.add_projects),
        ):
            for name, df in sheets.items():
                if any(k in name.lower() for k in keywords):
                    await handler(name, df)

        await run.score_new_leads()
        run.report_unmatched()

        import_rec.companies_imported = run.added["companies"]
        import_rec.contacts_imported = run.added["contacts"]
        import_rec.projects_imported = run.added["projects"]
        import_rec.status = "WARNINGS" if run.warnings else "COMPLETED"
        import_rec.warnings = run.warnings
        import_rec.errors = []
        await db.commit()

        return {
            "status": "SUCCESS",
            "import_id": import_rec.id,
            "filename": filename,
            "imported_companies": run.added["companies"],
            "imported_contacts": run.added["contacts"],
            "imported_open_roles": run.added["open_roles"],
            "imported_projects": run.added["projects"],
            "already_on_file": {kind: len(ids) for kind, ids in run.matched.items()},
            "filled_in": len(run.filled),
            "warnings": run.warnings,
            "errors": [],
        }


class _ImportRun:
    """One import: the records already in the workspace, plus what this workbook adds."""

    def __init__(self, db: AsyncSession, tenant_id: str):
        self.db = db
        self.tenant_id = tenant_id
        self.companies: dict[tuple, Company] = {}
        self.contacts: dict[tuple, Contact] = {}
        self.contacts_by_email: dict[tuple, Contact] = {}
        self.projects: dict[tuple, CompanyProject] = {}
        self.has_lead: set[str] = set()
        self.new_leads: list[tuple[Lead, Company]] = []
        self.added: Counter = Counter()
        self.on_file: set[str] = set()  # ids that existed before this import
        self.matched: dict[str, set[str]] = {
            "companies": set(), "contacts": set(), "open_roles": set(), "projects": set()
        }
        self.filled: set[str] = set()
        self.unmatched_projects: Counter = Counter()
        self.unnamed_rows: Counter = Counter()
        self.warnings: list[str] = []

    async def load_existing(self) -> None:
        async def rows(model):
            result = await self.db.execute(select(model).where(model.tenant_id == self.tenant_id))
            records = result.scalars().all()
            self.on_file.update(record.id for record in records)
            return records

        for company in await rows(Company):
            self.companies.setdefault(match_key(company.name), company)
        for contact in await rows(Contact):
            self._remember_contact(contact)
        for project in await rows(CompanyProject):
            self.projects.setdefault((project.company_id, *match_key(project.project_name)), project)
        self.has_lead = {lead.company_id for lead in await rows(Lead)}

    def _keep(self, kind: str, record: Any, values: dict[str, Any]) -> None:
        """The workbook mentions a record we already have: keep it and fill its gaps."""
        changed = fill_blanks(record, values)
        if record.id in self.on_file:
            self.matched[kind].add(record.id)
            if changed:
                self.filled.add(record.id)

    # ── Contacts are matched by name within a company, or by email address ──
    @staticmethod
    def _contact_key(company_id: str, first: str, last: str, title: str | None) -> tuple:
        if first == OPEN_ROLE:
            return (company_id, "role", *match_key(title))
        return (company_id, "person", *match_key(f"{first} {last}"))

    def _remember_contact(self, contact: Contact) -> None:
        key = self._contact_key(contact.company_id, contact.first_name, contact.last_name, contact.title)
        self.contacts.setdefault(key, contact)
        if contact.email:
            self.contacts_by_email.setdefault((contact.company_id, *match_key(contact.email)), contact)

    async def _company(self, name: str) -> Company:
        """Find or create an account, with the lead that puts it on the pipeline board."""
        company = self.companies.get(match_key(name))
        if company is None:
            company = Company(tenant_id=self.tenant_id, name=name, pipeline_stage="IDENTIFIED")
            self.db.add(company)
            await self.db.flush()
            self.companies[match_key(name)] = company
            self.added["companies"] += 1
        elif company.id in self.on_file:
            self.matched["companies"].add(company.id)
        if company.id not in self.has_lead:
            lead = Lead(tenant_id=self.tenant_id, company_id=company.id, pipeline_stage="IDENTIFIED")
            self.db.add(lead)
            self.has_lead.add(company.id)
            self.new_leads.append((lead, company))
        return company

    async def add_companies(self, sheet: str, df: pd.DataFrame) -> None:
        for _, row in df.iterrows():
            name = find_column_val(row, ["company", "company name", "account", "firm"])
            if not name:
                continue
            company = await self._company(name)
            sector = find_column_val(row, ["sector", "industry"])
            hq_focus = find_column_val(row, ["hq", "focus", "location"])
            service = find_column_val(row, ["lead service", "service", "offering"])
            self._keep("companies", company, {
                "domain": find_column_val(row, ["domain", "website"]),
                "industry": sector,
                "sector": sector,
                "size": find_column_val(row, ["size", "employees"]),
                "revenue": find_column_val(row, ["revenue"]),
                "priority": find_column_val(row, ["priority", "rank"]),
                "hq_focus": hq_focus,
                "location": hq_focus,
                "active_upcoming_work": find_column_val(row, ["active", "upcoming", "work", "project"]),
                "why_now_signal": find_column_val(row, ["why now", "why-now", "signal", "trigger"]),
                "recommended_service": service,
                "lead_service": service,
                "named_contacts_str": find_column_val(row, ["named", "contact", "target contact"]),
                "relationship_stage": find_column_val(row, ["relationship", "stage"]),
                "timing": find_column_val(row, ["timing", "timeframe"]),
                "recommended_next_action": find_column_val(row, ["next action", "recommended next action", "action"]),
                "company_source": find_column_val(row, ["source", "portfolio source"]),
                "project_source": find_column_val(row, ["project source"]),
                "notes": find_column_val(row, ["notes", "context"]),
            })

    async def add_contacts(self, sheet: str, df: pd.DataFrame) -> None:
        for _, row in df.iterrows():
            company_name = find_column_val(row, ["company", "company name", "account"])
            person = _person_name(row)
            title = find_column_val(row, ["title", "target role", "role"])
            if not company_name or not (person or title):
                self.unnamed_rows[sheet] += 1
                continue

            company = await self._company(company_name)
            first, last = person or (OPEN_ROLE, "")
            profile = find_column_val(row, ["public profile", "profile", "linkedin url"])
            profile = profile if is_url(profile) else None
            email = find_column_val(row, ["email", "public email"])
            email = email if email and "@" in email else None
            values = {
                "email": email,
                "public_email": email,
                "linkedin_url": profile if profile and "linkedin.com/" in profile.lower() else None,
                "public_profile": profile,
                "seniority": seniority_from_title(title),
                "why_this_person": find_column_val(row, ["why this person", "why", "relevance"]),
                "priority": find_column_val(row, ["priority", "influence"]),
                "suggested_channel": find_column_val(row, ["channel", "suggested channel"]),
                "opening_context": find_column_val(row, ["opening context", "context", "service angle"]),
                "linkedin_intro": find_column_val(row, ["linkedin intro", "intro"]),
                "next_best_action": find_column_val(row, ["next best action", "next action", "action"]),
                "notes": find_column_val(row, ["notes", "research status"]),
            }

            existing = self.contacts.get(self._contact_key(company.id, first, last, title))
            if not existing and email:
                existing = self.contacts_by_email.get((company.id, *match_key(email)))
            if existing:
                self._keep("contacts" if person else "open_roles", existing, values)
                continue

            contact = Contact(
                tenant_id=self.tenant_id,
                company_id=company.id,
                first_name=first,
                last_name=last,
                title=title or "Title not on file",
                relationship_status="NEW" if person else ROLE_PLACEHOLDER_STATUS,
                linkedin_status="NOT_STARTED",
                source=f"Sheet: {sheet}"[:64],
                **values,
            )
            self.db.add(contact)
            self._remember_contact(contact)
            self.added["contacts" if person else "open_roles"] += 1

    async def add_projects(self, sheet: str, df: pd.DataFrame) -> None:
        for _, row in df.iterrows():
            project_name = find_column_val(row, ["project", "program", "active project"])
            company_name = find_column_val(row, ["company", "company name", "account"])
            if not project_name or not company_name:
                continue
            company = self.companies.get(match_key(company_name))
            if not company:
                self.unmatched_projects[company_name] += 1
                continue

            source = find_column_val(row, ["source"])
            values = {
                "location": find_column_val(row, ["location", "hq"]),
                "stage": find_column_val(row, ["stage", "status"]),
                "sector": find_column_val(row, ["sector", "industry"]),
                "scale_context": find_column_val(row, ["scale", "context"]),
                "expected_completion": find_column_val(row, ["completion", "expected completion", "timeframe"]),
                "lead_quality": find_column_val(row, ["lead quality", "quality"]),
                "source": source,
                "source_url": source if is_url(source) else None,
                "verified": is_url(source),
            }
            key = (company.id, *match_key(project_name))
            existing = self.projects.get(key)
            if existing:
                self._keep("projects", existing, values)
                continue
            project = CompanyProject(
                tenant_id=self.tenant_id, company_id=company.id, project_name=project_name, **values
            )
            self.db.add(project)
            self.projects[key] = project
            self.added["projects"] += 1

    async def score_new_leads(self) -> None:
        """Score from the imported data, with the same rules a pursuit uses."""
        await self.db.flush()
        for lead, company in self.new_leads:
            facts = await load_account_facts(self.db, company)
            scoring = score_account(
                {**facts["company"], "projects": facts["projects"]},
                facts["contacts"][0] if facts["contacts"] else {},
            )
            lead.fit_score = scoring["fit_score"]
            lead.fit_classification = scoring["fit_classification"]
            lead.score_reasoning = scoring["reasoning_summary"]
            lead.positive_signals = scoring["positive_signals"]
            lead.negative_signals = scoring["negative_signals"]
            lead.score_confidence = scoring["confidence"]

    def report_unmatched(self) -> None:
        if self.unmatched_projects:
            names = ", ".join(f"{name} ({count})" for name, count in self.unmatched_projects.items())
            self.warnings.append(
                f"{sum(self.unmatched_projects.values())} project row(s) were not imported because their company "
                f"is not an account in this workspace: {names}. Match the company name to an account and import again."
            )
        for sheet, count in self.unnamed_rows.items():
            self.warnings.append(f"{count} row(s) in '{sheet}' were not imported: no company, or no name or role.")


excel_importer = ExcelImporter()
