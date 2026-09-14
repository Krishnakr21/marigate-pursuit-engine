import asyncio
import json
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.accounts import find_or_create_account
from app.core.database import get_db
from app.core.security import UserContext, get_current_user
from app.core.streaming import broadcaster, stream_steps
from app.workflows.pursuit import run_pursuit

router = APIRouter(prefix="/stream", tags=["Real-Time Streaming & Telemetry"])


class BroadcastEventRequest(BaseModel):
    event_type: str
    data: dict


class StreamPursuitRequest(BaseModel):
    company_id: str | None = None
    company_name: str | None = Field(None, max_length=255)


@router.post("/pursuit")
async def stream_pursuit_execution(
    payload: StreamPursuitRequest,
    db: AsyncSession = Depends(get_db),
    current_user: UserContext = Depends(get_current_user),
):
    """
    Run a real pursuit for an account and stream each agent's result as it finishes.

    Same work and same stored results as POST /accounts/pursue, including the approval. An unknown
    company name is added as a new account.
    """
    company = await find_or_create_account(db, current_user, payload.company_id, payload.company_name)
    await db.commit()  # so a slow run does not hold the database

    return StreamingResponse(
        stream_steps(
            lambda on_step: run_pursuit(db, company, current_user, on_step=on_step),
            context={"tenant_id": current_user.tenant_id, "company_name": company.name},
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/events")
async def stream_system_events(
    current_user: UserContext = Depends(get_current_user),
):
    """
    Server-Sent Events (SSE) broadcast channel for live platform events (pipeline updates, approvals, agents).
    """
    queue = broadcaster.subscribe(current_user.tenant_id)

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            # Yield initial connection heartbeat
            init_msg = {
                "event_type": "CONNECTED",
                "message": "Connected to Marigate Live Event Stream",
                "tenant_id": current_user.tenant_id,
            }
            yield f"data: {json.dumps(init_msg)}\n\n"

            while True:
                # Wait for broadcasted message or send periodic keepalive
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield data
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            broadcaster.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/broadcast")
async def broadcast_event(
    payload: BroadcastEventRequest,
    current_user: UserContext = Depends(get_current_user),
):
    """
    Broadcasts a custom event to this tenant's connected listeners.
    """
    data = {**payload.data, "tenant_id": current_user.tenant_id, "user_id": current_user.user_id}
    await broadcaster.broadcast(payload.event_type, data, tenant_id=current_user.tenant_id)
    return {"status": "BROADCASTED", "event_type": payload.event_type}
