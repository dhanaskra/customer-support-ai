from typing import Literal

from pydantic import BaseModel, Field

from app.modules.knowledge.answer_schemas import KnowledgeCitation


class AgentRequest(BaseModel):
    """Customer message sent to the AI agent."""

    message: str = Field(min_length=3, max_length=5000)


class OrderToolCall(BaseModel):
    """Tool decision returned by the AI."""

    tool_name: Literal[
        "get_order",
        "check_refund_eligibility",
        "none",
    ]
    external_order_id: str | None = None


class AgentResponse(BaseModel):
    """Response returned by the AI agent."""

    message: str
    tool_used: str | None = None
    order_details: dict | None = None
    citations: list[KnowledgeCitation] = Field(default_factory=list)
    escalation_required: bool = False
    ticket_id: int | None = None