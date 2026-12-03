import json

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.infrastructure.database.models import User
from app.infrastructure.llm.ollama import LLMError, OllamaChatService
from app.modules.agent.order_tools import OrderTools
from app.modules.agent.refund_tools import RefundTools
from app.modules.agent.schemas import AgentResponse, OrderToolCall
from app.modules.knowledge.answer_schemas import KnowledgeAnswerRequest
from app.modules.knowledge.answer_service import KnowledgeAnswerService
from app.modules.knowledge.embeddings import (
    EmbeddingError,
    create_embedding_service,
)
from app.modules.orders.service import OrderService
from app.modules.tickets.schemas import TicketCreateRequest
from app.modules.tickets.service import TicketService


class AgentOrchestrator:
    """Coordinate AI decisions and customer support tools."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.llm = OllamaChatService()

        order_service = OrderService(db)

        self.order_tools = OrderTools(order_service)
        self.refund_tools = RefundTools(order_service)

        # Initialize RAG only when a general support question needs it.
        self.knowledge_service: KnowledgeAnswerService | None = None

    def _get_knowledge_service(self) -> KnowledgeAnswerService:
        """Create the knowledge answer service when first required."""

        if self.knowledge_service is None:
            self.knowledge_service = KnowledgeAnswerService(
                db=self.db,
                embedding_service=create_embedding_service(),
                llm_service=self.llm,
            )

        return self.knowledge_service

    def _answer_from_knowledge(
        self,
        customer_id: int,
        message: str,
    ) -> AgentResponse:
        """Answer from knowledge or create a support ticket if unsupported."""

        try:
            knowledge_service = self._get_knowledge_service()

            result = knowledge_service.answer(
                KnowledgeAnswerRequest(query=message)
            )

        except EmbeddingError as exc:
            raise LLMError(
                "Knowledge retrieval is temporarily unavailable."
            ) from exc

        if not result.citations:
            customer = self.db.get(User, customer_id)

            if customer is None:
                raise LLMError(
                    "Unable to identify the customer for escalation."
                )

            ticket = TicketService(self.db).create_ticket(
                TicketCreateRequest(
                    subject=(
                        "AI assistant escalation: "
                        f"{message[:220]}"
                    ),
                    body=message,
                ),
                customer,
            )

            return AgentResponse(
                message=(
                    "I couldn't find a reliable answer in our help articles. "
                    "I've created a support ticket for your question. "
                    "A support team member will review it."
                ),
                tool_used="knowledge_base",
                escalation_required=True,
                ticket_id=ticket.id,
            )

        return AgentResponse(
            message=result.answer,
            tool_used="knowledge_base",
            citations=result.citations,
        )

    def handle_message(
        self,
        customer_id: int,
        message: str,
    ) -> AgentResponse:
        system_prompt = """
You are an e-commerce customer support AI agent.

Analyze the customer's message and decide which tool is required.

Available tools:

1. get_order

Use this when the customer asks about a specific order's status
and provides an order number.

2. check_refund_eligibility

Use this when the customer asks about a refund or refund eligibility
and provides an order number.

3. none

Use this for general customer support questions, including:
- Shipping and delivery policies
- Return and refund policies
- Payment information
- Account questions
- Product information
- Other help-center questions

General questions will be answered using the company's knowledge base.

For order lookup, return:
{
    "tool_name": "get_order",
    "external_order_id": "ORD-2026-001"
}

For refund eligibility, return:
{
    "tool_name": "check_refund_eligibility",
    "external_order_id": "ORD-2026-001"
}

For general questions, return:
{
    "tool_name": "none",
    "external_order_id": null
}

Return ONLY valid JSON. Do not include Markdown or explanations.
"""

        try:
            raw_response = self.llm.generate(
                system_prompt,
                message,
            )

            decision = OrderToolCall.model_validate(
                json.loads(raw_response)
            )

        except (json.JSONDecodeError, ValidationError) as exc:
            raise LLMError(
                "The AI returned an invalid tool decision."
            ) from exc

        # Handle order lookup.
        if decision.tool_name == "get_order":
            if not decision.external_order_id:
                return AgentResponse(
                    message=(
                        "Please provide your order number "
                        "so I can check its status."
                    )
                )

            result = self.order_tools.get_order(
                customer_id=customer_id,
                external_order_id=decision.external_order_id,
            )

            if not result["success"]:
                return AgentResponse(
                    message=(
                        "I couldn't find that order. "
                        "Please check your order number."
                    ),
                    tool_used="get_order",
                )

            order = result["order"]

            return AgentResponse(
                message=(
                    f"Your order {order['external_order_id']} "
                    f"is currently {order['status']}. "
                    f"Order amount: {order['currency']} "
                    f"{order['total_amount']}."
                ),
                tool_used="get_order",
                order_details=order,
            )

        # Handle refund eligibility check.
        if decision.tool_name == "check_refund_eligibility":
            if not decision.external_order_id:
                return AgentResponse(
                    message=(
                        "Please provide your order number "
                        "to check refund eligibility."
                    )
                )

            result = self.refund_tools.check_refund_eligibility(
                customer_id=customer_id,
                external_order_id=decision.external_order_id,
            )

            if not result["eligible"]:
                return AgentResponse(
                    message=result["reason"],
                    tool_used="check_refund_eligibility",
                )

            return AgentResponse(
                message=(
                    f"Your order {result['external_order_id']} "
                    f"is eligible for a refund of "
                    f"{result['currency']} {result['amount']}. "
                    "This is an eligibility check only, "
                    "not a refund approval."
                ),
                tool_used="check_refund_eligibility",
                order_details=result,
            )

        # General questions use the existing RAG service.
        return self._answer_from_knowledge(
            customer_id=customer_id,
            message=message,
        )