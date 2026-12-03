
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.modules.approvals.schemas import ApprovalDecisionRequest
from app.modules.approvals.service import ApprovalService


def test_support_agent_can_approve_refund_within_limit():
    db = MagicMock()

    refund = SimpleNamespace(
        id=1,
        ticket_id=20,
        status="pending",
        amount=Decimal("2499.00"),
        requested_by=1,
        approved_by=None,
        decision_note=None,
    )

    reviewer = SimpleNamespace(id=3, role="support_agent")
    ticket = SimpleNamespace(assigned_agent_id=3)

    approval = SimpleNamespace(
        status="pending",
        decided_by=None,
        decision_note=None,
    )

    db.get.side_effect = [refund, ticket]
    db.scalars.return_value.first.return_value = approval

    request = ApprovalDecisionRequest(
        decision="approved",
        decision_note="Refund approved after review.",
    )

    with patch(
        "app.modules.approvals.service.get_settings",
        return_value=SimpleNamespace(AGENT_REFUND_LIMIT=5000),
    ):
        service = ApprovalService(db)
        result = service.review_refund(
            refund_id=1,
            request=request,
            reviewer=reviewer,
        )

    assert result == approval
    assert refund.status == "approved"
    assert refund.approved_by == 3
    assert refund.decision_note == "Refund approved after review."

    assert approval.status == "approved"
    assert approval.decided_by == 3
    assert approval.decision_note == "Refund approved after review."

    audit_record = db.add.call_args.args[0]
    assert audit_record.actor_id == 3
    assert audit_record.action == "refund_approved"
    assert audit_record.entity_type == "refund_request"
    assert audit_record.entity_id == "1"
    assert audit_record.details == {
        "amount": "2499.00",
        "reviewer_role": "support_agent",
        "decision": "approved",
        "decision_note": "Refund approved after review.",
    }

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(approval)


def test_support_agent_cannot_approve_refund_above_limit():
    db = MagicMock()

    refund = SimpleNamespace(
        id=2,
        ticket_id=20,
        status="pending",
        amount=Decimal("7500.00"),
        requested_by=1,
        approved_by=None,
        decision_note=None,
    )

    reviewer = SimpleNamespace(id=3, role="support_agent")
    ticket = SimpleNamespace(assigned_agent_id=3)

    db.get.side_effect = [refund, ticket]

    request = ApprovalDecisionRequest(decision="approved")

    with patch(
        "app.modules.approvals.service.get_settings",
        return_value=SimpleNamespace(AGENT_REFUND_LIMIT=5000),
    ):
        service = ApprovalService(db)

        try:
            service.review_refund(
                refund_id=2,
                request=request,
                reviewer=reviewer,
            )
            raise AssertionError("Expected PermissionError was not raised.")
        except PermissionError as exc:
            assert str(exc) == (
                "Refunds above the agent limit require support lead approval."
            )

    db.commit.assert_not_called()
    db.add.assert_not_called()


def test_support_lead_can_approve_refund_above_agent_limit():
    db = MagicMock()

    refund = SimpleNamespace(
        id=3,
        status="pending",
        amount=Decimal("7500.00"),
        requested_by=1,
        approved_by=None,
        decision_note=None,
    )

    reviewer = SimpleNamespace(id=4, role="support_lead")

    approval = SimpleNamespace(
        status="pending",
        decided_by=None,
        decision_note=None,
    )

    db.get.return_value = refund
    db.scalars.return_value.first.return_value = approval

    request = ApprovalDecisionRequest(
        decision="approved",
        decision_note="High-value refund approved by support lead.",
    )

    with patch(
        "app.modules.approvals.service.get_settings",
        return_value=SimpleNamespace(AGENT_REFUND_LIMIT=5000),
    ):
        service = ApprovalService(db)
        result = service.review_refund(
            refund_id=3,
            request=request,
            reviewer=reviewer,
        )

    assert result == approval
    assert refund.status == "approved"
    assert refund.approved_by == 4
    assert approval.status == "approved"
    assert approval.decided_by == 4

    audit_record = db.add.call_args.args[0]
    assert audit_record.actor_id == 4
    assert audit_record.action == "refund_approved"
    assert audit_record.entity_id == "3"
    assert audit_record.details["reviewer_role"] == "support_lead"
    assert audit_record.details["amount"] == "7500.00"

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(approval)


def test_support_agent_can_reject_refund():
    db = MagicMock()

    refund = SimpleNamespace(
        id=4,
        ticket_id=20,
        status="pending",
        amount=Decimal("2000.00"),
        requested_by=1,
        approved_by=None,
        decision_note=None,
    )

    reviewer = SimpleNamespace(id=3, role="support_agent")
    ticket = SimpleNamespace(assigned_agent_id=3)

    approval = SimpleNamespace(
        status="pending",
        decided_by=None,
        decision_note=None,
    )

    db.get.side_effect = [refund, ticket]
    db.scalars.return_value.first.return_value = approval

    request = ApprovalDecisionRequest(
        decision="rejected",
        decision_note="Refund rejected after review.",
    )

    with patch(
        "app.modules.approvals.service.get_settings",
        return_value=SimpleNamespace(AGENT_REFUND_LIMIT=5000),
    ):
        service = ApprovalService(db)
        result = service.review_refund(
            refund_id=4,
            request=request,
            reviewer=reviewer,
        )

    assert result == approval
    assert refund.status == "rejected"
    assert refund.approved_by is None
    assert approval.status == "rejected"
    assert approval.decided_by == 3
    assert approval.decision_note == "Refund rejected after review."

    audit_record = db.add.call_args.args[0]
    assert audit_record.actor_id == 3
    assert audit_record.action == "refund_rejected"
    assert audit_record.entity_type == "refund_request"
    assert audit_record.entity_id == "4"
    assert audit_record.details == {
        "amount": "2000.00",
        "reviewer_role": "support_agent",
        "decision": "rejected",
        "decision_note": "Refund rejected after review.",
    }

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(approval)


def test_already_approved_refund_cannot_be_reviewed_again():
    db = MagicMock()

    refund = SimpleNamespace(
        id=5,
        status="approved",
        amount=Decimal("2000.00"),
        requested_by=1,
    )

    reviewer = SimpleNamespace(id=3, role="support_agent")
    db.get.return_value = refund

    request = ApprovalDecisionRequest(decision="rejected")
    service = ApprovalService(db)

    try:
        service.review_refund(
            refund_id=5,
            request=request,
            reviewer=reviewer,
        )
        raise AssertionError("Expected ValueError was not raised.")
    except ValueError as exc:
        assert str(exc) == "Only pending refund requests can be reviewed."

    db.commit.assert_not_called()
    db.add.assert_not_called()


def test_support_agent_cannot_review_unassigned_ticket_refund():
    db = MagicMock()

    refund = SimpleNamespace(
        id=6,
        ticket_id=20,
        status="pending",
        amount=Decimal("2000.00"),
        requested_by=1,
        approved_by=None,
        decision_note=None,
    )

    reviewer = SimpleNamespace(id=3, role="support_agent")
    ticket = SimpleNamespace(assigned_agent_id=4)

    db.get.side_effect = [refund, ticket]

    request = ApprovalDecisionRequest(decision="approved")
    service = ApprovalService(db)

    try:
        service.review_refund(
            refund_id=6,
            request=request,
            reviewer=reviewer,
        )
        raise AssertionError("Expected PermissionError was not raised.")
    except PermissionError as exc:
        assert str(exc) == (
            "Support agents can only review refunds for tickets assigned to them."
        )

    db.commit.assert_not_called()
    db.add.assert_not_called()
