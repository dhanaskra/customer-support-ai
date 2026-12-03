from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class OrderResponse(BaseModel):
    """Order details returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    external_order_id: str
    customer_id: int
    status: str
    total_amount: Decimal
    currency: str
    ordered_at: datetime
    delivered_at: datetime | None
    item_condition: str
    is_returnable: bool


class OrderCreateRequest(BaseModel):
    """Request schema for creating a test order."""

    external_order_id: str = Field(min_length=1, max_length=100)
    customer_id: int = Field(gt=0)
    status: str = Field(min_length=1, max_length=30)
    total_amount: Decimal = Field(gt=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    ordered_at: datetime
    delivered_at: datetime | None = None
    item_condition: str = Field(default="unused", min_length=1, max_length=30)
    is_returnable: bool = True