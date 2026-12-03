from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.modules.refunds.schemas import RefundRequestCreate
from app.modules.refunds.service import RefundService


@pytest.mark.parametrize(
    ("amount", "should_trigger"),
    [
        (Decimal("6000.00"), True),
        (Decimal("5000.00"), False),
        (Decimal("2499.00"), False),
    ],
)
def test_refund_workflow_trigger_depends_on_agent_limit(
    amount,
    should_trigger,
):
    db = MagicMock()

    customer = SimpleNamespace(
        id=1,
        role="customer",
    )

    ticket = SimpleNamespace(
        customer_id=1,
        order_id=10,
    )

    order = SimpleNamespace(
        customer_id=1,
        external_order_id="ORD-2026-010",
        total_amount=amount,
    )

    db.get.side_effect = [ticket, order]

    repository = MagicMock()
    repository.get_pending_by_order_id.return_value = None

    refund_record = MagicMock()
    refund_record.id = 101
    refund_record.ticket_id = 20
    refund_record.order_id = 10
    refund_record.requested_by = 1
    refund_record.amount = amount
    refund_record.status = "pending"

    approval_record = MagicMock()

    settings = SimpleNamespace(
        AGENT_REFUND_LIMIT=5000,
    )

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
        ),
        patch(
            "app.modules.refunds.service.Approval",
            return_value=approval_record,
        ),
        patch("app.modules.refunds.service.OrderService"),
        patch(
            "app.modules.refunds.service.RefundTools",
        ) as refund_tools_class,
        patch(
            "app.modules.refunds.service.get_settings",
            return_value=settings,
        ),
        patch(
            "app.modules.refunds.service.send_workflow_event",
        ) as mock_workflow,
    ):
        repository_class.return_value = repository

        refund_tools_class.return_value.check_refund_eligibility.return_value = {
            "eligible": True,
        }

        service = RefundService(db)
        result = service.create_refund_request(
            request,
            customer,
        )

    assert result == refund_record

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(refund_record)

    if should_trigger:
        mock_workflow.assert_called_once_with(
            "high_value_refund_requested",
            {
                "refund_id": 101,
                "ticket_id": 20,
                "order_id": 10,
                "requested_by": 1,
                "amount": str(amount),
                "status": "pending",
            },
        )
    else:
        mock_workflow.assert_not_called()