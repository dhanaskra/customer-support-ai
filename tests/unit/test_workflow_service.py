from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx

from app.infrastructure.workflow.n8n import send_workflow_event


def test_workflow_event_is_skipped_when_webhook_is_not_configured():
    settings = SimpleNamespace(
        N8N_WEBHOOK_URL=None,
        N8N_WEBHOOK_TIMEOUT=10,
    )

    with (
        patch(
            "app.infrastructure.workflow.n8n.get_settings",
            return_value=settings,
        ),
        patch("app.infrastructure.workflow.n8n.httpx.Client") as client,
    ):
        result = send_workflow_event(
            "urgent_ticket_classified",
            {"ticket_id": 1},
        )

    assert result is False
    client.assert_not_called()


def test_workflow_event_is_sent_successfully():
    settings = SimpleNamespace(
        N8N_WEBHOOK_URL="https://example.com/webhook",
        N8N_WEBHOOK_TIMEOUT=10,
    )

    response = MagicMock()
    client = MagicMock()
    client.post.return_value = response

    client_context = MagicMock()
    client_context.__enter__.return_value = client
    client_context.__exit__.return_value = False

    with (
        patch(
            "app.infrastructure.workflow.n8n.get_settings",
            return_value=settings,
        ),
        patch(
            "app.infrastructure.workflow.n8n.httpx.Client",
            return_value=client_context,
        ) as client_class,
    ):
        result = send_workflow_event(
            "urgent_ticket_classified",
            {"ticket_id": 1, "urgency": "critical"},
        )

    assert result is True

    client_class.assert_called_once_with(timeout=10)
    client.post.assert_called_once_with(
        "https://example.com/webhook",
        json={
            "event": "urgent_ticket_classified",
            "data": {
                "ticket_id": 1,
                "urgency": "critical",
            },
        },
    )
    response.raise_for_status.assert_called_once()


def test_workflow_http_error_does_not_raise_exception():
    settings = SimpleNamespace(
        N8N_WEBHOOK_URL="https://example.com/webhook",
        N8N_WEBHOOK_TIMEOUT=10,
    )

    client = MagicMock()
    client.post.side_effect = httpx.ConnectError(
        "Unable to connect"
    )

    client_context = MagicMock()
    client_context.__enter__.return_value = client
    client_context.__exit__.return_value = False

    with (
        patch(
            "app.infrastructure.workflow.n8n.get_settings",
            return_value=settings,
        ),
        patch(
            "app.infrastructure.workflow.n8n.httpx.Client",
            return_value=client_context,
        ),
    ):
        result = send_workflow_event(
            "high_value_refund_requested",
            {"refund_id": 10},
        )

    assert result is False