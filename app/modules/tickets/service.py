
from sqlalchemy.orm import Session

from app.infrastructure.database.models import Order, Ticket, User
from app.modules.tickets.repository import TicketRepository
from app.modules.tickets.schemas import TicketCreateRequest


class TicketService:
    """Business logic for customer support ticket operations."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = TicketRepository(db)

    def create_ticket(
        self,
        request: TicketCreateRequest,
        current_user: User,
    ) -> Ticket:
        """Create a ticket for the authenticated customer."""

        if current_user.role.lower() != "customer":
            raise PermissionError("Only customers can create support tickets.")

        if request.order_id is not None:
            order = self.db.get(Order, request.order_id)

            if order is None:
                raise ValueError("Order does not exist.")

            if order.customer_id != current_user.id:
                raise PermissionError(
                    "You can only create tickets for your own orders."
                )

        ticket = Ticket(
            customer_id=current_user.id,
            order_id=request.order_id,
            subject=request.subject.strip(),
            body=request.body.strip(),
            status="new",
        )

        return self.repository.create(ticket)

    def get_ticket(self, ticket_id: int) -> Ticket | None:
        """Retrieve a ticket by its ID."""

        return self.repository.get_by_id(ticket_id)

    def list_tickets(
        self,
        customer_id: int | None = None,
        assigned_agent_id: int | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Ticket]:
        """List tickets with filters and pagination."""

        return self.repository.list_tickets(
            customer_id=customer_id,
            assigned_agent_id=assigned_agent_id,
            status=status,
            limit=limit,
            offset=offset,
        )
