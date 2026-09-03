import logging
import uuid
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

class LinkedInProvider:
    async def send_message(self, recipient_url: str | None, message: str) -> dict[str, Any]:
        raise NotImplementedError


class MockLinkedInProvider(LinkedInProvider):
    """
    Mock LinkedIn adapter recording simulated LinkedIn outreach delivery.
    """
    async def send_message(self, recipient_url: str | None, message: str) -> dict[str, Any]:
        msg_id = f"ln_msg_{uuid.uuid4().hex[:8]}"
        logger.info(f"[MOCK LINKEDIN] Simulated message to {recipient_url} (ID: {msg_id})")
        return {
            "status": "DELIVERED",
            "simulated": True,  # nothing leaves this server
            "provider": "MockLinkedInProvider",
            "provider_message_id": msg_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "recipient_url": recipient_url
        }
