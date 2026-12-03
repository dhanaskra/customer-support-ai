
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ApprovalDecisionRequest(BaseModel):
    """Input required to approve or reject a refund."""

    decision: Literal["approved", "rejected"]
    decision_note: str | None = Field(default=None, max_length=2000)


class ApprovalResponse(BaseModel):
    """Approval decision details returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    action_type: str
    entity_type: str
    entity_id: str
    requested_by: int
    decided_by: int | None = None
    status: str
    decision_note: str | None = None
