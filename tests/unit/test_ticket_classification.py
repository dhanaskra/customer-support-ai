from unittest.mock import MagicMock, patch

import pytest

from app.infrastructure.llm.ollama import LLMError
from app.modules.tickets.classification import TicketClassificationService
from app.modules.tickets.schemas import TicketClassification


@pytest.fixture
def mock_ticket():
    ticket = MagicMock()
    ticket.id = 1
    ticket.customer_id = 10
    ticket.order_id = 20
    ticket.subject = "Delayed order delivery"
    ticket.body = "My order has not arrived."
    return ticket


def test_classify_ticket_success(mock_ticket):
    db = MagicMock()
    service = TicketClassificationService(db)

    ai_response = {
        "intent": "shipping",
        "urgency": "low",
        "sentiment": "negative",
        "classification_reason": "Customer reports a delivery delay.",
        "summary": "Order has not arrived.",
        "recommended_action": "Check tracking details.",
    }

    with (
        patch.object(
            service.repository,
            "get_by_id",
            return_value=mock_ticket,
        ),
        patch.object(
            service.llm,
            "generate",
            return_value=TicketClassification(
                **ai_response
            ).model_dump_json(),
        ),
        patch.object(
            service.repository,
            "update_classification",
        ) as mock_update,
        patch(
            "app.modules.tickets.classification.send_workflow_event",
        ) as mock_workflow,
    ):
        result = service.classify_ticket(1)

    assert result["ticket_id"] == 1
    assert result["intent"] == "shipping"
    assert result["urgency"] == "low"
    assert result["sentiment"] == "negative"

    mock_update.assert_called_once()
    mock_workflow.assert_called_once_with(
        "urgent_ticket_classified",
        {
            "ticket_id": 1,
            "customer_id": 10,
            "order_id": 20,
            "intent": "shipping",
            "urgency": "low",
            "sentiment": "negative",
            "classification_reason": (
                "Customer reports a delivery delay."
            ),
        },
    )


def test_classify_high_urgency_ticket_triggers_workflow(mock_ticket):
    db = MagicMock()
    service = TicketClassificationService(db)

    ai_response = {
        "intent": "payment",
        "urgency": "critical",
        "sentiment": "neutral",
        "classification_reason": "Payment issue requires immediate attention.",
        "summary": "Customer reports a payment issue.",
        "recommended_action": "Investigate the payment.",
    }

    with (
        patch.object(
            service.repository,
            "get_by_id",
            return_value=mock_ticket,
        ),
        patch.object(
            service.llm,
            "generate",
            return_value=TicketClassification(
                **ai_response
            ).model_dump_json(),
        ),
        patch.object(service.repository, "update_classification"),
        patch(
            "app.modules.tickets.classification.send_workflow_event",
        ) as mock_workflow,
    ):
        service.classify_ticket(1)

    mock_workflow.assert_called_once()
    assert mock_workflow.call_args.args[0] == "urgent_ticket_classified"


def test_classify_normal_ticket_does_not_trigger_workflow(mock_ticket):
    db = MagicMock()
    service = TicketClassificationService(db)

    ai_response = {
        "intent": "product",
        "urgency": "low",
        "sentiment": "positive",
        "classification_reason": "Customer is asking about a product.",
        "summary": "Product information request.",
        "recommended_action": "Provide product details.",
    }

    with (
        patch.object(
            service.repository,
            "get_by_id",
            return_value=mock_ticket,
        ),
        patch.object(
            service.llm,
            "generate",
            return_value=TicketClassification(
                **ai_response
            ).model_dump_json(),
        ),
        patch.object(service.repository, "update_classification"),
        patch(
            "app.modules.tickets.classification.send_workflow_event",
        ) as mock_workflow,
    ):
        service.classify_ticket(1)

    mock_workflow.assert_not_called()


def test_classify_ticket_not_found():
    db = MagicMock()
    service = TicketClassificationService(db)

    with (
        patch.object(
            service.repository,
            "get_by_id",
            return_value=None,
        ),
        pytest.raises(ValueError, match="Ticket not found."),
    ):
        service.classify_ticket(999)


def test_classify_ticket_invalid_json(mock_ticket):
    db = MagicMock()
    service = TicketClassificationService(db)

    with (
        patch.object(
            service.repository,
            "get_by_id",
            return_value=mock_ticket,
        ),
        patch.object(
            service.llm,
            "generate",
            return_value="This is not valid JSON",
        ),
        pytest.raises(LLMError, match="invalid JSON"),
    ):
        service.classify_ticket(1)