
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.modules.approvals.schemas import (
    ApprovalDecisionRequest,
    ApprovalResponse,
)
from app.modules.approvals.service import ApprovalService

approvals_router = APIRouter(
    prefix="/approvals",
    tags=["Refund Approvals"],
)


@approvals_router.post(
    "/refunds/{refund_id}/review",
    response_model=ApprovalResponse,
    status_code=status.HTTP_200_OK,
)
def review_refund(
    refund_id: int,
    request: ApprovalDecisionRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    if current_user.role.lower() not in {"support_agent", "support_lead"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only support agents and leads can review refunds.",
        )

    approval_service = ApprovalService(db)

    try:
        return approval_service.review_refund(
            refund_id=refund_id,
            request=request,
            reviewer=current_user,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
