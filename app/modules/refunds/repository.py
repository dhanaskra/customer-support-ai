
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.models import RefundRequest, Ticket


class RefundRepository:
    """Database operations for refund requests."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, refund_request: RefundRequest) -> RefundRequest:
        self.db.add(refund_request)
        self.db.commit()
        self.db.refresh(refund_request)
        return refund_request

    def get_by_id(self, refund_id: int) -> RefundRequest | None:
        return self.db.get(RefundRequest, refund_id)

    def get_by_order_id(self, order_id: int) -> list[RefundRequest]:
        statement = (
            select(RefundRequest)
            .where(RefundRequest.order_id == order_id)
            .order_by(RefundRequest.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def get_by_order_id_for_assigned_agent(
        self,
        order_id: int,
        agent_id: int,
    ) -> list[RefundRequest]:
        """Return only refunds linked to tickets assigned to this agent."""

        statement = (
            select(RefundRequest)
            .join(Ticket, RefundRequest.ticket_id == Ticket.id)
            .where(
                RefundRequest.order_id == order_id,
                Ticket.assigned_agent_id == agent_id,
            )
            .order_by(RefundRequest.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def get_pending_by_order_id(
        self,
        order_id: int,
    ) -> RefundRequest | None:
        statement = select(RefundRequest).where(
            RefundRequest.order_id == order_id,
            RefundRequest.status == "pending",
        )

        return self.db.scalars(statement).first()
