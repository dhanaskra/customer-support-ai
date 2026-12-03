from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.modules.orders.schemas import OrderCreateRequest, OrderResponse
from app.modules.orders.service import OrderService

orders_router = APIRouter(prefix="/orders", tags=["Orders"])


@orders_router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_order(
    request: OrderCreateRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    if current_user.role.lower() != "support_lead":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only support leads can create orders.",
        )

    service = OrderService(db)

    try:
        return service.create_order(request)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@orders_router.get(
    "/{order_id}",
    response_model=OrderResponse,
)
def get_order(
    order_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    service = OrderService(db)
    role = current_user.role.lower()

    if role == "customer":
        order = service.get_order(
            order_id=order_id,
            customer_id=current_user.id,
        )
    elif role == "support_agent":
        order = service.get_agent_order(
            order_id=order_id,
            agent_id=current_user.id,
        )
    elif role == "support_lead":
        order = service.get_order(order_id=order_id)
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view orders.",
        )

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    return order


@orders_router.get(
    "",
    response_model=list[OrderResponse],
)
def get_customer_orders(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
    
):
    service = OrderService(db)
    role = current_user.role.lower()

    if role == "customer":
        orders = service.get_customer_orders(current_user.id)
    elif role == "support_agent":
        orders = service.get_agent_orders(current_user.id)
    elif role == "support_lead":
        orders = service.get_all_orders()
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view orders.",
        )

    return orders