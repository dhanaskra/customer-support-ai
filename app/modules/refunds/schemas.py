
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class RefundRequestCreate(BaseModel):
    """Input required to create a refund request."""

    ticket_id: int = Field(gt=0)
    order_id: int = Field(gt=0)


class RefundRequestResponse(BaseModel):
    """Refund request details returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    order_id: int
    requested_by: int
    amount: Decimal
    status: str
    decision_note: str | None = None
