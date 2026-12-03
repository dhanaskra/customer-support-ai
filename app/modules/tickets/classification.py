import json

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.infrastructure.llm.ollama import LLMError, OllamaChatService
from app.infrastructure.workflow.n8n import send_workflow_event
from app.modules.tickets.repository import TicketRepository
from app.modules.tickets.schemas import TicketClassification


class TicketClassificationService:
    """Classify customer support tickets using an LLM."""

    def __init__(self, db: Session) -> None:
        self.repository = TicketRepository(db)
        self.llm = OllamaChatService()

    def classify_ticket(self, ticket_id: int) -> dict:
        ticket = self.repository.get_by_id(ticket_id)

        if ticket is None:
            raise ValueError("Ticket not found.")

        system_prompt = """
You are an expert e-commerce customer support ticket classifier.

Analyze the customer's support ticket and return ONLY a valid JSON object.

Use these exact classification values:

intent:
- shipping
- refund
- payment
- account
- product
- cancellation
- other

urgency:
- low
- medium
- high
- critical

sentiment:
- positive
- neutral
- negative

Return these fields:
- intent
- urgency
- sentiment
- classification_reason
- summary
- recommended_action

Do not include Markdown, explanations outside JSON, or code fences.
"""

        user_prompt = f"""
Ticket subject: {ticket.subject}

Ticket message:
{ticket.body}

Classify this ticket and return the required JSON.
"""

        try:
            raw_response = self.llm.generate(
                system_prompt,
                user_prompt,
            )
            classification_data = json.loads(raw_response)
            classification = TicketClassification.model_validate(
                classification_data
            )

        except json.JSONDecodeError as exc:
            raise LLMError(
                "The AI returned an invalid JSON classification."
            ) from exc

        except ValidationError as exc:
            raise LLMError(
                "The AI classification did not match the required format."
            ) from exc

        # Save the classification before triggering the external workflow.
        self.repository.update_classification(
            ticket=ticket,
            intent=classification.intent,
            urgency=classification.urgency,
            sentiment=classification.sentiment,
            classification_reason=classification.classification_reason,
        )

        # Trigger n8n for high-priority or negative-sentiment tickets.
        if (
            classification.urgency in {"high", "critical"}
            or classification.sentiment == "negative"
        ):
            send_workflow_event(
                "urgent_ticket_classified",
                {
                    "ticket_id": ticket.id,
                    "customer_id": ticket.customer_id,
                    "order_id": ticket.order_id,
                    "intent": classification.intent,
                    "urgency": classification.urgency,
                    "sentiment": classification.sentiment,
                    "classification_reason": (
                        classification.classification_reason
                    ),
                },
            )

        return {
            "ticket_id": ticket.id,
            **classification.model_dump(),
        }