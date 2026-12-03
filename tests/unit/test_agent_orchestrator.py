import json
from unittest.mock import MagicMock, patch

import pytest

from app.infrastructure.llm.ollama import LLMError
from app.modules.agent.orchestrator import AgentOrchestrator
from app.modules.knowledge.answer_schemas import (
    KnowledgeAnswerResponse,
    KnowledgeCitation,
)


@pytest.fixture
def agent_dependencies():
    db = MagicMock()

    with (
        patch(
            "app.modules.agent.orchestrator.OllamaChatService"
        ) as llm_class,
        patch(
            "app.modules.agent.orchestrator.OrderService"
        ),
        patch(
            "app.modules.agent.orchestrator.OrderTools"
        ),
        patch(
            "app.modules.agent.orchestrator.RefundTools"
        ),
        patch(
            "app.modules.agent.orchestrator.create_embedding_service"
        ) as embedding_factory,
        patch(
            "app.modules.agent.orchestrator.KnowledgeAnswerService"
        ) as knowledge_class,
    ):
        llm = llm_class.return_value

        yield {
            "db": db,
            "llm": llm,
            "embedding_factory": embedding_factory,
            "knowledge_class": knowledge_class,
        }


def test_general_question_uses_knowledge_base(agent_dependencies):
    dependencies = agent_dependencies

    citation = KnowledgeCitation(
        article_id="ART-001",
        title="Shipping Policy",
        category="shipping",
        section_title="Delivery timelines",
    )

    knowledge_response = KnowledgeAnswerResponse(
        answer="Standard delivery usually takes 3 to 5 business days.",
        citations=[citation],
    )

    dependencies["llm"].generate.return_value = json.dumps(
        {
            "tool_name": "none",
            "external_order_id": None,
        }
    )

    dependencies[
        "knowledge_class"
    ].return_value.answer.return_value = knowledge_response

    service = AgentOrchestrator(dependencies["db"])

    result = service.handle_message(
        customer_id=1,
        message="How long does standard delivery take?",
    )

    assert result.message == (
        "Standard delivery usually takes 3 to 5 business days."
    )
    assert result.tool_used == "knowledge_base"
    assert len(result.citations) == 1
    assert result.citations[0].article_id == "ART-001"
    assert result.citations[0].title == "Shipping Policy"

    dependencies["embedding_factory"].assert_called_once()

    dependencies[
        "knowledge_class"
    ].return_value.answer.assert_called_once()


def test_order_question_does_not_initialize_knowledge_base(
    agent_dependencies,
):
    dependencies = agent_dependencies

    dependencies["llm"].generate.return_value = json.dumps(
        {
            "tool_name": "get_order",
            "external_order_id": "ORD-2026-001",
        }
    )

    service = AgentOrchestrator(dependencies["db"])

    service.order_tools.get_order = MagicMock(
        return_value={
            "success": True,
            "order": {
                "external_order_id": "ORD-2026-001",
                "status": "delivered",
                "currency": "INR",
                "total_amount": "2499.00",
            },
        }
    )

    result = service.handle_message(
        customer_id=1,
        message="Where is my order ORD-2026-001?",
    )

    assert result.tool_used == "get_order"
    assert "delivered" in result.message
    assert result.citations == []

    dependencies["embedding_factory"].assert_not_called()
    dependencies["knowledge_class"].assert_not_called()


def test_knowledge_embedding_failure_raises_llm_error(
    agent_dependencies,
):
    from app.modules.knowledge.embeddings import EmbeddingError

    dependencies = agent_dependencies

    dependencies["llm"].generate.return_value = json.dumps(
        {
            "tool_name": "none",
            "external_order_id": None,
        }
    )

    dependencies[
        "knowledge_class"
    ].return_value.answer.side_effect = EmbeddingError(
        "Embedding request failed"
    )

    service = AgentOrchestrator(dependencies["db"])

    with pytest.raises(
        LLMError,
        match="Knowledge retrieval is temporarily unavailable",
    ):
        service.handle_message(
            customer_id=1,
            message="What is your return policy?",
        )

def test_unsupported_question_creates_escalation_ticket(
    agent_dependencies,
):
    dependencies = agent_dependencies

    dependencies["llm"].generate.return_value = json.dumps(
        {
            "tool_name": "none",
            "external_order_id": None,
        }
    )

    dependencies[
        "knowledge_class"
    ].return_value.answer.return_value = KnowledgeAnswerResponse(
        answer=(
            "I couldn't find enough information. "
            "A support agent needs to review this."
        ),
        citations=[],
    )

    customer = MagicMock()
    customer.id = 1
    customer.role = "customer"
    dependencies["db"].get.return_value = customer

    with patch(
        "app.modules.agent.orchestrator.TicketService"
    ) as ticket_service_class:
        ticket_service_class.return_value.create_ticket.return_value = (
            MagicMock(id=42)
        )

        service = AgentOrchestrator(dependencies["db"])

        result = service.handle_message(
            customer_id=1,
            message="Can you arrange a special delivery outside your policy?",
        )

    assert result.escalation_required is True
    assert result.ticket_id == 42
    assert result.citations == []
    assert "support ticket" in result.message.lower()

    ticket_service_class.return_value.create_ticket.assert_called_once()