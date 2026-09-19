import asyncio
import json

import pytest

from app.core.streaming import SystemEventBroadcaster, stream_steps
from app.domain.models.models import Approval, Company


def _events(text: str) -> list[dict]:
    return [json.loads(line.removeprefix("data: ")) for line in text.split("\n") if line.startswith("data: ")]


@pytest.mark.asyncio
async def test_stream_shows_the_real_run(client, db_session, account, auth_headers):
    res = await client.post("/api/v1/stream/pursuit", json={"company_id": account.id}, headers=auth_headers)
    assert res.status_code == 200
    assert "text/event-stream" in res.headers["content-type"]

    events = _events(res.text)
    assert [e["phase"] for e in events] == ["INIT", "RESEARCH", "DISCOVERY", "SCORING", "SYNTHESIS", "GOVERNANCE"]
    assert [e["step"] for e in events] == [1, 2, 3, 4, 5, 6]
    assert "Jordan Sample" in events[2]["message"]
    assert events[4]["data"]["body_text"].startswith("Hi Jordan,")

    # The last event points at an approval that exists, and the score matches the stored lead.
    gate = events[5]["data"]
    assert events[5]["progress"] == 100 and gate["requires_review"] is True
    approval = await db_session.get(Approval, gate["approval_id"])
    assert approval.status == "PENDING"
    leads = (await client.get("/api/v1/leads", headers=auth_headers)).json()
    assert leads[0]["fit_score"] == events[3]["data"]["fit_score"]


@pytest.mark.asyncio
async def test_stream_without_a_contact_ends_without_an_approval(client, db_session, account, auth_headers):
    db_session.add(Company(id="comp_empty", tenant_id=account.tenant_id, name="Empty Co"))
    await db_session.commit()
    res = await client.post("/api/v1/stream/pursuit", json={"company_name": "Empty Co"}, headers=auth_headers)
    last = _events(res.text)[-1]
    assert last["data"]["status"] == "NEEDS_CONTACT" and last["data"]["requires_review"] is False


@pytest.mark.asyncio
async def test_stream_adds_a_company_that_is_not_on_file(client, account, auth_headers):
    for name in ("Acme  Global ", "acme global"):  # the second run finds the first one's account
        res = await client.post("/api/v1/stream/pursuit", json={"company_name": name}, headers=auth_headers)
        assert _events(res.text)[-1]["data"]["status"] == "NEEDS_CONTACT"
    names = [a["name"] for a in (await client.get("/api/v1/accounts", headers=auth_headers)).json()]
    assert sorted(names) == ["Acme Global", "Harbor Builders"]


@pytest.mark.asyncio
@pytest.mark.parametrize("body,status", [
    ({"company_id": "no-such-id"}, 404), ({"company_name": "  "}, 400), ({}, 400), ({"company_name": "x" * 256}, 422),
])
async def test_stream_needs_a_usable_account(client, account, auth_headers, body, status):
    res = await client.post("/api/v1/stream/pursuit", json=body, headers=auth_headers)
    assert res.status_code == status
    assert len((await client.get("/api/v1/accounts", headers=auth_headers)).json()) == 1


@pytest.mark.asyncio
async def test_steps_arrive_while_the_job_is_running():
    release = asyncio.Event()

    async def job(on_step):
        await on_step({"n": 1})
        await release.wait()
        await on_step({"n": 2})

    stream = stream_steps(job, context={})
    assert '"n": 1' in await asyncio.wait_for(anext(stream), 1)  # before the job has finished
    release.set()
    assert '"n": 2' in await asyncio.wait_for(anext(stream), 1)


@pytest.mark.asyncio
async def test_failure_is_streamed_without_leaking_details():
    async def job(on_step):
        raise RuntimeError("password=hunter2")

    events = [json.loads(e.removeprefix("data: ")) async for e in stream_steps(job, context={})]
    assert [e["phase"] for e in events] == ["ERROR"]
    assert "hunter2" not in events[0]["message"]


@pytest.mark.asyncio
async def test_disconnecting_stops_the_job():
    stopped = asyncio.Event()

    async def job(on_step):
        await on_step({"n": 1})
        try:
            await asyncio.sleep(60)
        finally:
            stopped.set()

    stream = stream_steps(job, context={})
    await anext(stream)
    await stream.aclose()
    assert stopped.is_set()


@pytest.mark.asyncio
async def test_broadcast_stays_inside_the_tenant():
    channel = SystemEventBroadcaster()
    mine, theirs = channel.subscribe("tenant_a"), channel.subscribe("tenant_b")
    await channel.broadcast("NOTE", {"message": "hi"}, tenant_id="tenant_a")
    assert mine.qsize() == 1 and theirs.qsize() == 0


@pytest.mark.asyncio
async def test_stream_broadcast_endpoint(client, account, auth_headers):
    payload = {"event_type": "PIPELINE_STAGE_CHANGED", "data": {"company_id": "comp_100", "new_stage": "WON"}}
    res = await client.post("/api/v1/stream/broadcast", json=payload, headers=auth_headers)
    assert res.status_code == 200
    assert res.json() == {"status": "BROADCASTED", "event_type": "PIPELINE_STAGE_CHANGED"}
