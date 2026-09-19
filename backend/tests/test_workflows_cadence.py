"""Cadence lifecycle, and the rule that nothing gets past the approval gate without a reviewer."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.approvals.engine import hitl_engine
from app.domain.models.models import Approval, Company, Lead, Meeting, OutreachMessage, Tenant
from app.workflows.cadence import cadence_engine

TENANT = "tenant_marigate_default"
URL = "/api/v1/workflows/cadence"


async def _at_gate(db, company, steps=None):
    """A cadence whose current step has a draft waiting for approval."""
    workflow = await cadence_engine.create_cadence(db=db, tenant_id=TENANT, company_id=company.id, custom_steps=steps)
    if steps is None:
        await cadence_engine.execute_step(db=db, workflow_id=workflow.id)
    result = await cadence_engine.execute_step(db=db, workflow_id=workflow.id)
    assert result["status"] == "WAITING_APPROVAL"
    return workflow, result["executed_step"]["approval_id"]


async def _approve(db, approval_id):
    return await hitl_engine.approve(db=db, approval_id=approval_id, user_id="usr_reviewer_001", tenant_id=TENANT)


@pytest.mark.asyncio
async def test_full_cadence_needs_both_approvals(db_session, account):
    workflow = await cadence_engine.create_cadence(db=db_session, tenant_id=TENANT, company_id=account.id)
    assert workflow.id.startswith("cad_")
    assert (workflow.status, workflow.current_step_index, workflow.total_steps) == ("ACTIVE", 0, 4)

    research = await cadence_engine.execute_step(db=db_session, workflow_id=workflow.id)
    assert research["executed_step"]["action_type"] == "RESEARCH_ACCOUNT"
    assert (research["status"], research["current_step_index"]) == ("ACTIVE", 1)
    assert "Marina District Phase 2" in account.research_summary  # it did something

    for step_index in (1, 2):
        drafted = await cadence_engine.execute_step(db=db_session, workflow_id=workflow.id)
        # The step is not done until its draft is approved.
        assert (drafted["status"], drafted["current_step_index"]) == ("WAITING_APPROVAL", step_index)
        await _approve(db_session, drafted["executed_step"]["approval_id"])
        await db_session.refresh(workflow)
        assert (workflow.status, workflow.current_step_index) == ("ACTIVE", step_index + 1)

    last = await cadence_engine.execute_step(db=db_session, workflow_id=workflow.id)
    assert (last["status"], last["current_step_index"]) == ("COMPLETED", 4)
    assert [entry["status"] for entry in workflow.execution_history] == ["SUCCESS", "APPROVED", "APPROVED", "SUCCESS"]
    assert len((await db_session.execute(select(Meeting))).scalars().all()) == 1


@pytest.mark.asyncio
async def test_stepping_again_does_not_skip_the_approval(client, db_session, account, auth_headers):
    """The original bug: four clicks reached COMPLETED with both approvals pending."""
    workflow, _ = await _at_gate(db_session, account)
    for _ in range(4):
        res = await client.post(f"{URL}/{workflow.id}/step", headers=auth_headers)
        assert res.status_code == 400
        assert "waiting for approval" in res.json()["detail"]
    detail = (await client.get(f"{URL}/{workflow.id}", headers=auth_headers)).json()
    assert (detail["status"], detail["current_step_index"]) == ("WAITING_APPROVAL", 1)
    assert len((await db_session.execute(select(Approval))).scalars().all()) == 1


@pytest.mark.asyncio
async def test_pause_and_resume_does_not_skip_the_approval(client, db_session, account, auth_headers):
    workflow, approval_id = await _at_gate(db_session, account)
    assert (await client.post(f"{URL}/{workflow.id}/pause", headers=auth_headers)).json()["status"] == "PAUSED"
    assert (await client.post(f"{URL}/{workflow.id}/step", headers=auth_headers)).status_code == 400

    resumed = await client.post(f"{URL}/{workflow.id}/resume", headers=auth_headers)
    assert resumed.json()["status"] == "WAITING_APPROVAL"
    assert (await client.post(f"{URL}/{workflow.id}/step", headers=auth_headers)).status_code == 400
    # Resuming when it is not paused is refused, so it cannot be used to force ACTIVE either.
    assert (await client.post(f"{URL}/{workflow.id}/resume", headers=auth_headers)).status_code == 400

    await _approve(db_session, approval_id)
    assert (await client.post(f"{URL}/{workflow.id}/step", headers=auth_headers)).status_code == 200


@pytest.mark.asyncio
async def test_approving_while_paused_moves_on_but_stays_paused(db_session, account):
    workflow, approval_id = await _at_gate(db_session, account)
    await cadence_engine.pause_cadence(db=db_session, workflow_id=workflow.id)
    await _approve(db_session, approval_id)
    await db_session.refresh(workflow)
    assert (workflow.status, workflow.current_step_index) == ("PAUSED", 2)
    assert (await cadence_engine.resume_cadence(db=db_session, workflow_id=workflow.id)).status == "ACTIVE"


@pytest.mark.asyncio
async def test_last_step_completes_only_when_approved(db_session, account):
    steps = [{"name": "Only step", "action_type": "DRAFT_OUTREACH", "channel": "EMAIL", "requires_hitl": True}]
    workflow, approval_id = await _at_gate(db_session, account, steps)
    assert workflow.status == "WAITING_APPROVAL"
    await _approve(db_session, approval_id)
    await db_session.refresh(workflow)
    assert (workflow.status, workflow.current_step_index) == ("COMPLETED", 1)


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["DRAFT_OUTREACH", "SEND_EMAIL", "send_linkedin"])
async def test_custom_steps_cannot_switch_the_gate_off(client, db_session, account, auth_headers, action):
    created = await client.post(URL, headers=auth_headers, json={
        "company_id": account.id,
        "custom_steps": [{"name": "Sneaky", "action_type": action, "requires_hitl": False}],
    })
    assert created.status_code == 201
    assert created.json()["steps_config"][0]["requires_hitl"] is True
    step = await client.post(f"{URL}/{created.json()['id']}/step", headers=auth_headers)
    assert step.json()["status"] == "WAITING_APPROVAL"


@pytest.mark.asyncio
async def test_rejection_pauses_and_resuming_writes_a_new_draft(client, db_session, account, auth_headers):
    workflow, approval_id = await _at_gate(db_session, account)
    res = await client.post(
        f"/api/v1/approvals/{approval_id}/reject", json={"rejection_reason": "Wrong tone"}, headers=auth_headers
    )
    assert res.status_code == 200
    detail = (await client.get(f"{URL}/{workflow.id}", headers=auth_headers)).json()
    assert (detail["status"], detail["current_step_index"]) == ("PAUSED", 1)
    assert "Wrong tone" in detail["execution_history"][-1]["note"]

    await client.post(f"{URL}/{workflow.id}/resume", headers=auth_headers)
    again = (await client.post(f"{URL}/{workflow.id}/step", headers=auth_headers)).json()
    assert (again["status"], again["current_step_index"]) == ("WAITING_APPROVAL", 1)
    assert again["executed_step"]["approval_id"] != approval_id


@pytest.mark.asyncio
@pytest.mark.parametrize("via", ["list cadences", "approve"])
async def test_expired_approval_pauses_the_cadence(client, db_session, account, auth_headers, via):
    workflow, approval_id = await _at_gate(db_session, account)
    approval = await db_session.get(Approval, approval_id)
    approval.created_at = datetime.now(timezone.utc) - timedelta(hours=50)
    await db_session.commit()

    if via == "approve":
        res = await client.post(f"/api/v1/approvals/{approval_id}/approve", headers=auth_headers)
        assert res.status_code == 400 and "EXPIRED" in res.json()["detail"]
    else:
        await client.get(URL, headers=auth_headers)

    await db_session.refresh(workflow)
    await db_session.refresh(approval)
    assert (approval.status, workflow.status, workflow.current_step_index) == ("EXPIRED", "PAUSED", 1)


@pytest.mark.asyncio
async def test_cadence_api_create_list_and_details(client, db_session, account, auth_headers):
    created = await client.post(
        URL, json={"company_id": account.id, "title": "Harbor 14-Day Pursuit"}, headers=auth_headers
    )
    assert created.status_code == 201
    assert created.json()["title"] == "Harbor 14-Day Pursuit"
    workflow_id = created.json()["id"]
    assert workflow_id in [w["id"] for w in (await client.get(URL, headers=auth_headers)).json()]
    details = (await client.get(f"{URL}/{workflow_id}", headers=auth_headers)).json()
    assert len(details["steps_config"]) == 4


@pytest.mark.asyncio
async def test_cadence_can_be_created_by_company_name(client, db_session, account, auth_headers):
    existing = await client.post(URL, json={"company_name": " harbor builders"}, headers=auth_headers)
    assert existing.json()["company_id"] == account.id

    new = await client.post(URL, json={"company_name": "Acme Global"}, headers=auth_headers)
    assert new.status_code == 201 and new.json()["title"] == "10-Day Multi-Touch Cadence for Acme Global"
    added = await db_session.get(Company, new.json()["company_id"])
    assert added.name == "Acme Global" and added.tenant_id == TENANT

    assert (await client.post(URL, json={}, headers=auth_headers)).status_code == 400


@pytest.mark.asyncio
async def test_cadence_needs_an_account_in_this_workspace(client, db_session, account, auth_headers):
    db_session.add(Tenant(id="tenant_other", name="Other"))
    await db_session.flush()
    db_session.add(Company(id="comp_other", tenant_id="tenant_other", name="Someone Else's Account"))
    await db_session.commit()
    for company_id in ("no-such-company", "comp_other"):
        res = await client.post(URL, json={"company_id": company_id}, headers=auth_headers)
        assert res.status_code == 404
    res = await client.post(URL, json={"company_id": account.id, "contact_id": "nobody"}, headers=auth_headers)
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_outreach_step_without_a_contact_explains_itself(client, db_session, auth_headers):
    db_session.add(Tenant(id=TENANT, name="Marigate"))
    await db_session.flush()
    db_session.add(Company(id="comp_empty", tenant_id=TENANT, name="Empty Co"))
    await db_session.commit()
    workflow_id = (await client.post(URL, json={"company_id": "comp_empty"}, headers=auth_headers)).json()["id"]
    assert (await client.post(f"{URL}/{workflow_id}/step", headers=auth_headers)).status_code == 200
    res = await client.post(f"{URL}/{workflow_id}/step", headers=auth_headers)
    assert res.status_code == 400 and "No named contact" in res.json()["detail"]
    assert (await client.get(f"{URL}/{workflow_id}", headers=auth_headers)).json()["status"] == "ACTIVE"


# ── Approvals act on their own records ───────────────────────────────────────

@pytest.mark.asyncio
async def test_approving_updates_only_its_own_message_and_lead(client, db_session, account, auth_headers):
    """The original marked any pending message as sent and booked against the newest lead."""
    pursued = (await client.post(
        "/api/v1/accounts/pursue", json={"company_id": account.id}, headers=auth_headers
    )).json()
    other = Company(id="comp_newer", tenant_id=TENANT, name="Newer Co")
    db_session.add(other)
    await db_session.flush()
    newer_lead = Lead(id="lead_newer", tenant_id=TENANT, company_id=other.id)
    bystander = OutreachMessage(
        id="msg_bystander", tenant_id=TENANT, lead_id="lead_newer", channel="EMAIL", body_text="Not this one",
        created_at=datetime.now(timezone.utc) - timedelta(hours=1),
    )
    db_session.add_all([newer_lead, bystander])
    await db_session.commit()

    approval = pursued["approval_required"]
    res = await client.post(f"/api/v1/approvals/{approval['id']}/approve", headers=auth_headers, json={
        "edited_payload": {
            "body_text": "Edited by the reviewer", "outreach_message_id": "msg_bystander", "lead_id": "lead_newer",
        }
    })
    assert res.status_code == 200

    await db_session.refresh(bystander)
    assert (bystander.approval_status, bystander.sent_at, bystander.body_text) == ("PENDING", None, "Not this one")
    message = await db_session.get(OutreachMessage, approval["entity_id"])
    await db_session.refresh(message)
    assert (message.approval_status, message.body_text) == ("APPROVED", "Edited by the reviewer")
    meetings = (await db_session.execute(select(Meeting))).scalars().all()
    assert [m.lead_id for m in meetings] == [pursued["lead_id"]]


@pytest.mark.asyncio
async def test_an_approved_item_cannot_be_rejected(client, db_session, account, auth_headers):
    _, approval_id = await _at_gate(db_session, account)
    assert (await client.post(f"/api/v1/approvals/{approval_id}/approve", headers=auth_headers)).status_code == 200
    res = await client.post(f"/api/v1/approvals/{approval_id}/reject", json={}, headers=auth_headers)
    assert res.status_code == 400 and "final state" in res.json()["detail"]
    assert (await db_session.get(Approval, approval_id)).status == "APPROVED"


@pytest.mark.asyncio
async def test_pursuing_twice_leaves_one_draft_to_review(client, db_session, account, auth_headers):
    for _ in range(2):
        await client.post("/api/v1/accounts/pursue", json={"company_id": account.id}, headers=auth_headers)
    pending = (await client.get("/api/v1/approvals?status=PENDING", headers=auth_headers)).json()
    assert len(pending) == 1
    assert len((await db_session.execute(select(Lead))).scalars().all()) == 1


@pytest.mark.asyncio
async def test_email_without_an_address_stays_pending(client, db_session, account, auth_headers):
    _, approval_id = await _at_gate(db_session, account)
    res = await client.post(
        f"/api/v1/approvals/{approval_id}/approve", json={"edited_payload": {"to_email": ""}}, headers=auth_headers
    )
    assert res.status_code == 400 and "no recipient address" in res.json()["detail"]
    approval = await db_session.get(Approval, approval_id)
    await db_session.refresh(approval)
    assert (approval.status, approval.draft_payload["to_email"]) == ("PENDING", "jordan@example.com")
