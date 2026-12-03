from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.models import Order, Ticket


class OrderRepository:
    """Database operations for customer orders."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, order: Order) -> Order:
        self.db.add(order)
        self.db.commit()
        self.db.refresh(order)
        return order

    def get_by_id(self, order_id: int) -> Order | None:
        return self.db.scalar(
            select(Order).where(Order.id == order_id)
        )

    def get_by_external_order_id(
        self,
        external_order_id: str,
    ) -> Order | None:
        return self.db.scalar(
            select(Order).where(
                Order.external_order_id == external_order_id
            )
        )

    def get_by_customer_id(self, customer_id: int) -> list[Order]:
        query = (
            select(Order)
            .where(Order.customer_id == customer_id)
            .order_by(Order.ordered_at.desc())
        )
        return list(self.db.scalars(query).all())
    def get_all(self) -> list[Order]:
        """Retrieve all orders, newest first."""
        query = select(Order).order_by(Order.ordered_at.desc())
        return list(self.db.scalars(query).all())

    def get_by_assigned_agent_id(self, agent_id: int) -> list[Order]:
        """Retrieve orders linked to tickets assigned to an agent."""
        query = (
            select(Order)
            .join(Ticket, Ticket.order_id == Order.id)
            .where(Ticket.assigned_agent_id == agent_id)
            .distinct()
            .order_by(Order.ordered_at.desc())
        )

        return list(self.db.scalars(query).all())

    def get_by_id_for_assigned_agent(
        self,
        order_id: int,
        agent_id: int,
    ) -> Order | None:
        """Retrieve an order linked to a ticket assigned to an agent."""
        query = (
            select(Order)
            .join(Ticket, Ticket.order_id == Order.id)
            .where(
                Order.id == order_id,
                Ticket.assigned_agent_id == agent_id,
            )
            .distinct()
        )

        return self.db.scalar(query)