from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.infrastructure.database.models import Order, User
from app.modules.orders.repository import OrderRepository
from app.modules.orders.schemas import OrderCreateRequest


class OrderService:
    """Business logic for customer order management."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = OrderRepository(db)

    def create_order(self, request: OrderCreateRequest) -> Order:
        customer = self.db.get(User, request.customer_id)

        if customer is None:
            raise ValueError("Customer does not exist.")

        if customer.role.lower() != "customer":
            raise ValueError("Orders can only be created for customers.")

        existing_order = self.repository.get_by_external_order_id(
            request.external_order_id
        )

        if existing_order is not None:
            raise ValueError("An order with this external order ID already exists.")

        order = Order(
            external_order_id=request.external_order_id.strip(),
            customer_id=request.customer_id,
            status=request.status.strip().lower(),
            total_amount=Decimal(request.total_amount),
            currency=request.currency.upper(),
            ordered_at=request.ordered_at or datetime.now(UTC),
            delivered_at=request.delivered_at,
            item_condition=request.item_condition.strip().lower(),
            is_returnable=request.is_returnable,
        )

        return self.repository.create(order)

    def get_order(
        self,
        order_id: int | None = None,
        external_order_id: str | None = None,
        customer_id: int | None = None,
    ) -> Order | None:
        if order_id is not None:
            order = self.repository.get_by_id(order_id)
        elif external_order_id is not None:
            order = self.repository.get_by_external_order_id(
                external_order_id
            )
        else:
            raise ValueError("Provide an order ID or external order ID.")

        if order is None:
            return None

        if customer_id is not None and order.customer_id != customer_id:
            return None

        return order

    def get_customer_orders(self, customer_id: int) -> list[Order]:
        customer = self.db.get(User, customer_id)

        if customer is None or customer.role.lower() != "customer":
            raise ValueError("Customer does not exist.")

        return self.repository.get_by_customer_id(customer_id)

    def get_agent_orders(self, agent_id: int) -> list[Order]:
        """Retrieve orders associated with tickets assigned to an agent."""
        return self.repository.get_by_assigned_agent_id(agent_id)
    def get_agent_order(
        self,
        order_id: int,
        agent_id: int,
    ) -> Order | None:
        """Retrieve an order accessible to a specific support agent."""
        return self.repository.get_by_id_for_assigned_agent(
            order_id=order_id,
            agent_id=agent_id,
        )
    def get_all_orders(self) -> list[Order]:
        """Retrieve all orders for support lead access."""
        return self.repository.get_all()