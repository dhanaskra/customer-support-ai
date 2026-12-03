from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.infrastructure.database.models import (
    Approval,
    Order,
    RefundRequest,
    Ticket,
    User,
)
from app.infrastructure.workflow.n8n import send_workflow_event
from app.modules.agent.refund_tools import RefundTools
from app.modules.audit.service import record_audit_event
from app.modules.orders.service import OrderService
from app.modules.refunds.repository import RefundRepository
from app.modules.refunds.schemas import RefundRequestCreate


class RefundService:
    """Business logic for refund request management."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = RefundRepository(db)

    def create_refund_request(
        self,
        request: RefundRequestCreate,
        current_user: User,
    ) -> RefundRequest:
        """Validate and create a refund request for the authenticated customer."""

        if current_user.role.lower() != "customer":
            raise PermissionError("Only customers can submit refund requests.")

        ticket = self.db.get(Ticket, request.ticket_id)

        if ticket is None:
            raise ValueError("Ticket does not exist.")

        if ticket.customer_id != current_user.id:
            raise ValueError("Ticket does not belong to this customer.")

        if ticket.order_id != request.order_id:
            raise ValueError("Ticket is not associated with this order.")

        order = self.db.get(Order, request.order_id)

        if order is None:
            raise ValueError("Order does not exist.")

        if order.customer_id != current_user.id:
            raise ValueError("Order does not belong to this customer.")

        if self.repository.get_pending_by_order_id(request.order_id):
            raise ValueError("A pending refund request already exists.")

        order_service = OrderService(self.db)
        refund_tools = RefundTools(order_service)

        eligibility = refund_tools.check_refund_eligibility(
            customer_id=current_user.id,
            external_order_id=order.external_order_id,
        )

        if not eligibility["eligible"]:
            raise ValueError(eligibility["reason"])

        refund_request = RefundRequest(
            ticket_id=request.ticket_id,
            order_id=request.order_id,
            requested_by=current_user.id,
            amount=order.total_amount,
            status="pending",
            decision_note="Refund request submitted for human approval.",
        )

        self.db.add(refund_request)
        self.db.flush()

        approval = Approval(
            action_type="refund",
            entity_type="refund_request",
            entity_id=str(refund_request.id),
            requested_by=current_user.id,
            status="pending",
            decision_note="Awaiting support team review.",
        )

        self.db.add(approval)

        record_audit_event(
            db=self.db,
            actor_id=current_user.id,
            action="refund_requested",
            entity_type="refund_request",
            entity_id=str(refund_request.id),
            details={
                "ticket_id": request.ticket_id,
                "order_id": request.order_id,
                "amount": str(refund_request.amount),
                "status": "pending",
            },
        )

        # Persist the refund and audit record first.
        self.db.commit()
        self.db.refresh(refund_request)

        # Trigger n8n for refunds above the agent approval limit.
        settings = get_settings()
        agent_refund_limit = Decimal(
            str(settings.AGENT_REFUND_LIMIT)
        )

        if Decimal(str(refund_request.amount)) > agent_refund_limit:
            send_workflow_event(
                "high_value_refund_requested",
                {
                    "refund_id": refund_request.id,
                    "ticket_id": refund_request.ticket_id,
                    "order_id": refund_request.order_id,
                    "requested_by": refund_request.requested_by,
                    "amount": str(refund_request.amount),
                    "status": refund_request.status,
                },
            )

        return refund_request

    def get_refund_request(
        self,
        refund_id: int,
        current_user: User,
    ) -> RefundRequest | None:
        """Retrieve a refund only when the authenticated user has access."""

        refund = self.repository.get_by_id(refund_id)

        if refund is None:
            return None

        role = current_user.role.lower()

        if role == "support_lead":
            return refund

        if role == "customer":
            return refund if refund.requested_by == current_user.id else None

        if role == "support_agent":
            ticket = self.db.get(Ticket, refund.ticket_id)

            if ticket is not None and ticket.assigned_agent_id == current_user.id:
                return refund

        return None

    def get_order_refund_history(
        self,
        order_id: int,
        current_user: User,
    ) -> list[RefundRequest] | None:
        """Retrieve order refund history after checking access."""

        order = self.db.get(Order, order_id)

        if order is None:
            return None

        role = current_user.role.lower()

        if role == "customer":
            if order.customer_id != current_user.id:
                return None

            return self.repository.get_by_order_id(order_id)

        if role == "support_agent":
            assigned_ticket = self.db.scalar(
                select(Ticket.id)
                .where(
                    Ticket.order_id == order_id,
                    Ticket.assigned_agent_id == current_user.id,
                )
                .limit(1)
            )

            if assigned_ticket is None:
                return None

            return self.repository.get_by_order_id_for_assigned_agent(
                order_id=order_id,
                agent_id=current_user.id,
            )

        if role == "support_lead":
            return self.repository.get_by_order_id(order_id)

        return None