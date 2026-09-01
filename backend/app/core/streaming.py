import asyncio
import json
import logging
import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SystemEventBroadcaster:
    """In-memory broadcast channel for Server-Sent Events. Events stay inside their tenant."""

    def __init__(self):
        self._subscribers: dict[asyncio.Queue, str] = {}

    def subscribe(self, tenant_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._subscribers[q] = tenant_id
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subscribers.pop(q, None)

    async def broadcast(self, event_type: str, data: dict[str, Any], tenant_id: str) -> None:
        payload = {
            "event_id": str(uuid.uuid4()),
            "event_type": event_type,
            "data": data,
            "timestamp": _now_iso(),
        }
        raw = f"data: {json.dumps(payload)}\n\n"
        for q, subscriber_tenant in list(self._subscribers.items()):
            if subscriber_tenant == tenant_id:
                q.put_nowait(raw)


broadcaster = SystemEventBroadcaster()


async def stream_steps(
    run: Callable[[Callable[[dict[str, Any]], Awaitable[None]]], Awaitable[Any]],
    context: dict[str, Any],
) -> AsyncGenerator[str, None]:
    """
    Run a job and stream each step it reports, as it reports it.

    `run` receives an async callback to call with each step. A failure is sent as a final
    ERROR event, because the 200 response has already started by then.
    """
    queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

    async def job() -> None:
        try:
            await run(queue.put)
        except Exception as exc:
            logger.exception("Streamed run failed")
            message = str(exc) if isinstance(exc, ValueError) else "The run failed. Check the server log."
            await queue.put({"phase": "ERROR", "message": message, "data": {}})
        finally:
            await queue.put(None)

    task = asyncio.create_task(job())
    try:
        while (step := await queue.get()) is not None:
            event = {"event_id": str(uuid.uuid4()), "timestamp": _now_iso(), **context, **step}
            yield f"data: {json.dumps(event, default=str)}\n\n"
        await task
    finally:
        # The reader went away: stop working. Results are committed only at the end of a run.
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
