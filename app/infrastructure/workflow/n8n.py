
import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def send_workflow_event(event_type: str, data: dict[str, Any]) -> bool:
    """Send an event to n8n without allowing webhook failures to break the app."""

    settings = get_settings()

    if not settings.N8N_WEBHOOK_URL:
        return False

    payload = {
        "event": event_type,
        "data": data,
    }

    try:
        with httpx.Client(timeout=settings.N8N_WEBHOOK_TIMEOUT) as client:
            response = client.post(
                settings.N8N_WEBHOOK_URL,
                json=payload,
            )
            response.raise_for_status()
    except httpx.HTTPError:
        logger.exception("Failed to deliver n8n event: %s", event_type)
        return False

    return True
