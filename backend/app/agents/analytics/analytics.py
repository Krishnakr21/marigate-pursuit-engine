import collections
from typing import Any

from sqlalchemy import func, select

from app.agents.base import BaseAgent
from app.agents.facts import ROLE_PLACEHOLDER_STATUS
from app.core.database import AsyncSessionLocal
from app.domain.models.models import Approval, Company, Contact, Lead, Meeting, OutreachMessage
from app.domain.schemas.schemas import AnalyticsResponse

HELD_MEETING_STATUSES = ("BOOKED", "SCHEDULED", "ANALYZED")  # a proposal is not a booking


class AnalyticsAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_id="analytics_agent",
            name="Analytics Agent",
            version="2.0.0",
            capabilities=["kpi_computation", "conversion_forecasting", "weekly_recommendations"],
            supported_tasks=["compute_analytics"]
        )

    async def _query_stats(self, db, tenant_id: str) -> dict:
        """Run all DB queries against the provided session."""
        # ── Accounts ──────────────────────────────────────────────────
        companies_result = await db.execute(
            select(Company).where(Company.tenant_id == tenant_id)
        )
        companies = companies_result.scalars().all()
        total_accounts = len(companies)

        # Pipeline stage distribution
        stage_dist: dict[str, int] = dict(collections.Counter(
            (c.pipeline_stage or "IDENTIFIED") for c in companies
        ))

        # Industry breakdown – normalise compound strings ("Developer / Residential" → "Developer")
        industry_counter: collections.Counter = collections.Counter()
        for c in companies:
            raw = (c.industry or "Not stated").strip()
            primary = raw.split("/")[0].strip() if "/" in raw else raw
            industry_counter[primary] += 1
        top_industries = dict(industry_counter.most_common(10))

        # A LOW-fit account stops at RESEARCHED, so that stage does not count as qualified.
        qualified_leads = stage_dist.get("QUALIFIED", 0)
        high_fit_result = await db.execute(
            select(func.count(func.distinct(Lead.company_id))).where(
                Lead.tenant_id == tenant_id, Lead.fit_classification == "HIGH"
            )
        )
        high_value_leads = high_fit_result.scalar() or 0

        # ── Contacts ─────────────────────────────────────────────────
        contacts_result = await db.execute(
            select(func.count(Contact.id)).where(
                Contact.tenant_id == tenant_id, Contact.relationship_status != ROLE_PLACEHOLDER_STATUS
            )
        )
        total_contacts = contacts_result.scalar() or 0

        # ── Outreach ─────────────────────────────────────────────────
        outreach_result = await db.execute(
            select(func.count(OutreachMessage.id)).where(
                OutreachMessage.tenant_id == tenant_id,
                OutreachMessage.approval_status == "APPROVED"
            )
        )
        outreach_sent = outreach_result.scalar() or 0

        # ── Approvals ────────────────────────────────────────────────
        approvals_result = await db.execute(
            select(func.count(Approval.id)).where(
                Approval.tenant_id == tenant_id,
                Approval.status == "PENDING"
            )
        )
        approvals_pending = approvals_result.scalar() or 0

        # ── Meetings ─────────────────────────────────────────────────
        meetings_result = await db.execute(
            select(func.count(Meeting.id)).where(
                Meeting.tenant_id == tenant_id,
                Meeting.status.in_(HELD_MEETING_STATUSES)
            )
        )
        meetings_booked = meetings_result.scalar() or 0

        # ── Replies, as recorded on contacts ─────────────────────────
        progress_result = await db.execute(
            select(Contact.linkedin_status, func.count(Contact.id))
            .where(Contact.tenant_id == tenant_id)
            .group_by(Contact.linkedin_status)
        )
        progress = {status: count for status, count in progress_result.all()}
        replied = sum(progress.get(status, 0) for status in ("RESPONSE_RECEIVED", "COMPLETED"))
        contacted = replied + progress.get("CONTACTED", 0)

        return dict(
            total_accounts=total_accounts,
            stage_dist=stage_dist,
            top_industries=top_industries,
            qualified_leads=qualified_leads,
            high_value_leads=high_value_leads,
            total_contacts=total_contacts,
            outreach_sent=outreach_sent,
            approvals_pending=approvals_pending,
            meetings_booked=meetings_booked,
            contacted=contacted,
            replied=replied,
        )

    async def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        tenant_id = payload.get("tenant_id", "tenant_marigate_default")

        # Tests can inject a db session via "_db_session" to avoid event-loop conflicts
        injected_db = payload.get("_db_session")
        if injected_db is not None:
            stats = await self._query_stats(injected_db, tenant_id)
        else:
            async with AsyncSessionLocal() as db:
                stats = await self._query_stats(db, tenant_id)

        total_accounts = stats["total_accounts"]
        outreach_sent = stats["outreach_sent"]
        meetings_booked = stats["meetings_booked"]
        approvals_pending = stats["approvals_pending"]
        total_contacts = stats["total_contacts"]
        qualified_leads = stats["qualified_leads"]
        high_value_leads = stats["high_value_leads"]
        top_industries = stats["top_industries"]
        stage_dist = stats["stage_dist"]

        # ── Derived KPIs ─────────────────────────────────────────────────
        contacted, replied = stats["contacted"], stats["replied"]
        response_rate = round(replied / contacted * 100, 1) if contacted else None
        meeting_conversion_rate = (
            round(min(meetings_booked / outreach_sent, 1) * 100, 1) if outreach_sent else None
        )
        pipeline_value_usd = total_accounts * 75_000.0  # estimated avg deal size

        # ── Weekly Recommendations (dynamic) ─────────────────────────────
        recs: list[str] = []
        if total_accounts == 0:
            recs.append("Upload your pursuit workbook to begin tracking target accounts.")
        else:
            recs.append(
                f"You have {total_accounts} target accounts on file. "
                f"{qualified_leads} at the qualified stage."
            )
        if total_contacts > 0:
            recs.append(
                f"{total_contacts} named contacts are on file."
            )
        if approvals_pending > 0:
            recs.append(
                f"Review {approvals_pending} pending outreach drafts in the Approval Center."
            )
        if outreach_sent > 0:
            recs.append(
                f"{outreach_sent} outreach messages approved. "
                + (f"{replied} of {contacted} contacted people have replied." if contacted else "No replies recorded yet.")
            )
        if len(recs) < 3:
            recs.append("Run Deep Research on a target account to generate AI-ranked contacts and outreach drafts.")

        output = AnalyticsResponse(
            total_target_accounts=total_accounts,
            qualified_leads=qualified_leads,
            high_value_leads=high_value_leads,
            outreach_sent=outreach_sent,
            approvals_pending=approvals_pending,
            followups_due=0,
            response_rate=response_rate,
            meeting_conversion_rate=meeting_conversion_rate,
            meetings_booked=meetings_booked,
            pipeline_value_usd=pipeline_value_usd,
            total_contacts=total_contacts,
            industry_breakdown=top_industries,
            pipeline_stage_distribution=stage_dist,
            weekly_recommendations=recs,
        )
        return output.model_dump()
