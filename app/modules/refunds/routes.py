
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.modules.refunds.schemas import (
    RefundRequestCreate,
    RefundRequestResponse,
)
from app.modules.refunds.service import RefundService

refunds_router = APIRouter(
    prefix="/refunds",
    tags=["Refund Management"],
)


@refunds_router.post(
    "/",
    response_model=RefundRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_refund_request(
    request: RefundRequestCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    if current_user.role.lower() != "customer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only customers can submit refund requests.",
        )

    refund_service = RefundService(db)

    try:
        return refund_service.create_refund_request(request, current_user)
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


@refunds_router.get(
    "/orders/{order_id}/history",
    response_model=list[RefundRequestResponse],
)
def get_order_refund_history(
    order_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    refund_service = RefundService(db)

    history = refund_service.get_order_refund_history(
        order_id,
        current_user,
    )

    if history is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    return history


@refunds_router.get(
    "/{refund_id}",
    response_model=RefundRequestResponse,
)
def get_refund_request(
    refund_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    refund_service = RefundService(db)

    refund_request = refund_service.get_refund_request(
        refund_id,
        current_user,
    )

    if refund_request is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund request does not exist.",
        )

    return refund_request
