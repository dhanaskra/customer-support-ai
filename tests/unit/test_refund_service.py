
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

from app.modules.refunds.schemas import RefundRequestCreate
from app.modules.refunds.service import RefundService


def test_create_refund_request_successfully():
    db = MagicMock()

    customer = SimpleNamespace(id=1, role="customer")
    ticket = SimpleNamespace(customer_id=1, order_id=10)
    order = SimpleNamespace(
        customer_id=1,
        external_order_id="ORD-2026-010",
        total_amount=Decimal("2499.00"),
    )

    db.get.side_effect = [ticket, order]

    repository = MagicMock()
    repository.get_pending_by_order_id.return_value = None

    refund_record = MagicMock()
    refund_record.id = 101
    refund_record.amount = Decimal("2499.00")

    approval_record = MagicMock()

    request = RefundRequestCreate(
        ticket_id=20,
        order_id=10,
    )

    with (
        patch(
            "app.modules.refunds.service.RefundRepository",
        ) as repository_class,
        patch(
            "app.modules.refunds.service.RefundRequest",
            return_value=refund_record,
        ) as refund_class,
        patch(
            "app.modules.refunds.service.Approval",
            return_value=approval_record,
        ) as approval_class,
        patch(
            "app.modules.refunds.service.OrderService",
        ),
        patch(
            "app.modules.refunds.service.RefundTools",
        ) as refund_tools_class,
    ):
        repository_class.return_value = repository

        refund_tools_class.return_value.check_refund_eligibility.return_value = {
            "eligible": True,
        }

        service = RefundService(db)
        result = service.create_refund_request(request, customer)

    assert result == refund_record

    refund_class.assert_called_once_with(
        ticket_id=20,
        order_id=10,
        requested_by=1,
        amount=Decimal("2499.00"),
        status="pending",
        decision_note="Refund request submitted for human approval.",
    )

    approval_class.assert_called_once_with(
        action_type="refund",
        entity_type="refund_request",
        entity_id="101",
        requested_by=1,
        status="pending",
        decision_note="Awaiting support team review.",
    )

    assert db.add.call_args_list[:2] == [
        call(refund_record),
        call(approval_record),
    ]

    audit_record = db.add.call_args_list[2].args[0]

    assert audit_record.action == "refund_requested"
    assert audit_record.entity_type == "refund_request"
    assert audit_record.entity_id == "101"
    assert audit_record.actor_id == customer.id
    assert audit_record.details == {
        "ticket_id": 20,
        "order_id": 10,
        "amount": "2499.00",
        "status": "pending",
    }

    db.flush.assert_called_once()
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(refund_record)


def test_create_refund_request_fails_for_invalid_customer():
    db = MagicMock()

    invalid_user = SimpleNamespace(
        id=999,
        role="support_agent",
    )

    service = RefundService(db)

    request = RefundRequestCreate(
        ticket_id=20,
        order_id=10,
    )

    try:
        service.create_refund_request(request, invalid_user)
        raise AssertionError("Expected PermissionError was not raised.")
    except PermissionError as exc:
        assert str(exc) == "Only customers can submit refund requests."

    db.add.assert_not_called()
    db.commit.assert_not_called()
    db.get.assert_not_called()


def test_create_refund_request_fails_for_ticket_ownership_mismatch():
    db = MagicMock()

    customer = SimpleNamespace(id=1, role="customer")
    ticket = SimpleNamespace(customer_id=2, order_id=10)

    db.get.return_value = ticket

    service = RefundService(db)

    request = RefundRequestCreate(
        ticket_id=20,
        order_id=10,
    )

    try:
        service.create_refund_request(request, customer)
        raise AssertionError("Expected ValueError was not raised.")
    except ValueError as exc:
        assert str(exc) == "Ticket does not belong to this customer."

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_create_refund_request_fails_when_pending_request_exists():
    db = MagicMock()

    customer = SimpleNamespace(id=1, role="customer")
    ticket = SimpleNamespace(customer_id=1, order_id=10)
    order = SimpleNamespace(
        customer_id=1,
        external_order_id="ORD-2026-010",
        total_amount=Decimal("2499.00"),
    )

    db.get.side_effect = [ticket, order]

    repository = MagicMock()
    repository.get_pending_by_order_id.return_value = (
        SimpleNamespace(id=100, status="pending")
    )

    with patch(
        "app.modules.refunds.service.RefundRepository",
    ) as repository_class:
        repository_class.return_value = repository

        service = RefundService(db)

        request = RefundRequestCreate(
            ticket_id=20,
            order_id=10,
        )

        try:
            service.create_refund_request(request, customer)
            raise AssertionError("Expected ValueError was not raised.")
        except ValueError as exc:
            assert str(exc) == "A pending refund request already exists."

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_create_refund_request_fails_when_order_is_not_eligible():
    db = MagicMock()

    customer = SimpleNamespace(id=1, role="customer")
    ticket = SimpleNamespace(customer_id=1, order_id=10)
    order = SimpleNamespace(
        customer_id=1,
        external_order_id="ORD-2026-010",
        total_amount=Decimal("2499.00"),
    )

    db.get.side_effect = [ticket, order]

    repository = MagicMock()
    repository.get_pending_by_order_id.return_value = None

    with (
        patch(
            "app.modules.refunds.service.RefundRepository",
        ) as repository_class,
        patch(
            "app.modules.refunds.service.OrderService",
        ),
        patch(
            "app.modules.refunds.service.RefundTools",
        ) as refund_tools_class,
    ):
        repository_class.return_value = repository

        refund_tools_class.return_value.check_refund_eligibility.return_value = {
            "eligible": False,
            "reason": "Order is not eligible for a refund.",
        }

        service = RefundService(db)

        request = RefundRequestCreate(
            ticket_id=20,
            order_id=10,
        )

        try:
            service.create_refund_request(request, customer)
            raise AssertionError("Expected ValueError was not raised.")
        except ValueError as exc:
            assert str(exc) == "Order is not eligible for a refund."

    db.add.assert_not_called()
    db.commit.assert_not_called()
