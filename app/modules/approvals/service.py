from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.infrastructure.database.models import (
    Approval,
    RefundRequest,
    Ticket,
    User,
)
from app.modules.approvals.schemas import ApprovalDecisionRequest
from app.modules.audit.service import record_audit_event


class ApprovalService:
    """Handle human approval and rejection of refund requests."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()

    def review_refund(
        self,
        refund_id: int,
        request: ApprovalDecisionRequest,
        reviewer: User,
    ) -> Approval:
        """Approve or reject a refund using the authenticated reviewer."""

        refund = self.db.get(RefundRequest, refund_id)

        if refund is None:
            raise ValueError("Refund request does not exist.")

        if refund.status != "pending":
            raise ValueError("Only pending refund requests can be reviewed.")

        reviewer_role = reviewer.role.lower()

        if reviewer_role not in {"support_agent", "support_lead"}:
            raise PermissionError(
                "Only support agents and leads can review refunds."
            )

        # Agents can review only refunds linked to their assigned tickets.
        if reviewer_role == "support_agent":
            ticket = self.db.get(Ticket, refund.ticket_id)

            if ticket is None or ticket.assigned_agent_id != reviewer.id:
                raise PermissionError(
                    "Support agents can only review refunds for tickets "
                    "assigned to them."
                )

        # Only support leads can approve refunds above the agent limit.
        refund_limit = Decimal(str(self.settings.AGENT_REFUND_LIMIT))

        if refund.amount > refund_limit and reviewer_role != "support_lead":
            raise PermissionError(
                "Refunds above the agent limit require support lead approval."
            )

        approval_statement = select(Approval).where(
            Approval.action_type == "refund",
            Approval.entity_type == "refund_request",
            Approval.entity_id == str(refund_id),
        )

        approval = self.db.scalars(approval_statement).first()

        decision_note = request.decision_note or (
            f"Refund request {request.decision} by {reviewer_role}."
        )

        if approval is None:
            approval = Approval(
                action_type="refund",
                entity_type="refund_request",
                entity_id=str(refund_id),
                requested_by=refund.requested_by,
                decided_by=reviewer.id,
                status=request.decision,
                decision_note=decision_note,
            )
            self.db.add(approval)
        else:
            if approval.status != "pending":
                raise ValueError(
                    "This refund approval has already been reviewed."
                )

            approval.decided_by = reviewer.id
            approval.status = request.decision
            approval.decision_note = decision_note

        refund.status = request.decision

        if request.decision == "approved":
            refund.approved_by = reviewer.id

        refund.decision_note = decision_note

        record_audit_event(
            db=self.db,
            actor_id=reviewer.id,
            action=f"refund_{request.decision}",
            entity_type="refund_request",
            entity_id=str(refund_id),
            details={
                "amount": str(refund.amount),
                "reviewer_role": reviewer_role,
                "decision": request.decision,
                "decision_note": decision_note,
            },
        )

        self.db.commit()
        self.db.refresh(approval)
        return approval
