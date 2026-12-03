
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.models import Ticket


class TicketRepository:
    """Database operations for customer support tickets."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, ticket: Ticket) -> Ticket:
        """Save a new ticket."""

        self.db.add(ticket)
        self.db.commit()
        self.db.refresh(ticket)
        return ticket

    def get_by_id(self, ticket_id: int) -> Ticket | None:
        """Retrieve a ticket by its ID."""

        return self.db.scalar(
            select(Ticket).where(Ticket.id == ticket_id)
        )

    def list_tickets(
        self,
        customer_id: int | None = None,
        assigned_agent_id: int | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Ticket]:
        """Retrieve tickets with optional filters."""

        query = select(Ticket)

        if customer_id is not None:
            query = query.where(Ticket.customer_id == customer_id)

        if assigned_agent_id is not None:
            query = query.where(
                Ticket.assigned_agent_id == assigned_agent_id
            )

        if status is not None:
            query = query.where(Ticket.status == status)

        query = (
            query.order_by(Ticket.created_at.desc())
            .limit(limit)
            .offset(offset)
        )

        return list(self.db.scalars(query).all())

    def update_classification(
        self,
        ticket: Ticket,
        intent: str,
        urgency: str,
        sentiment: str,
        classification_reason: str,
    ) -> Ticket:
        """Update the AI classification fields of a ticket."""

        ticket.intent = intent
        ticket.urgency = urgency
        ticket.sentiment = sentiment
        ticket.classification_reason = classification_reason

        self.db.commit()
        self.db.refresh(ticket)

        return ticket
