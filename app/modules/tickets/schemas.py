
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.knowledge.answer_schemas import KnowledgeCitation


class TicketCreateRequest(BaseModel):
    order_id: int | None = Field(default=None, gt=0)
    subject: str = Field(min_length=3, max_length=255)
    body: str = Field(min_length=5, max_length=10000)


class TicketClassification(BaseModel):
    intent: Literal[
        "shipping",
        "refund",
        "payment",
        "account",
        "product",
        "cancellation",
        "other",
    ]
    urgency: Literal["low", "medium", "high", "critical"]
    sentiment: Literal["positive", "neutral", "negative"]
    classification_reason: str
    summary: str
    recommended_action: str


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    assigned_agent_id: int | None
    order_id: int | None
    subject: str
    body: str
    status: str
    intent: str | None
    urgency: str | None
    sentiment: str | None
    classification_reason: str | None
    draft_response: str | None
    created_at: datetime
    updated_at: datetime


class TicketClassificationResponse(BaseModel):
    ticket_id: int
    intent: str
    urgency: str
    sentiment: str
    classification_reason: str
    summary: str
    recommended_action: str


class TicketDraftUpdateRequest(BaseModel):
    draft_response: str = Field(min_length=1, max_length=10000)


class TicketDraftResponse(BaseModel):
    ticket_id: int
    draft_response: str
    citations: list[KnowledgeCitation] = Field(default_factory=list)


class TicketReplyApprovalResponse(BaseModel):
    ticket_id: int
    approved: bool
    sent: bool
    message: str
