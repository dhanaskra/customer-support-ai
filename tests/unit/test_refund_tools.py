from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.modules.agent.refund_tools import RefundTools


def create_order(
    status: str = "delivered",
    delivered_at: datetime | None = None,
    item_condition: str = "unused",
    is_returnable: bool = True,
):
    return SimpleNamespace(
        external_order_id="ORD-2026-001",
        status=status,
        ordered_at=datetime.now(UTC),
        delivered_at=delivered_at or datetime.now(UTC),
        item_condition=item_condition,
        is_returnable=is_returnable,
        total_amount=Decimal("2499.00"),
        currency="INR",
    )


def check_eligibility(order):
    order_service = MagicMock()
    order_service.get_order.return_value = order

    refund_tools = RefundTools(order_service)

    return refund_tools.check_refund_eligibility(
        customer_id=1,
        external_order_id="ORD-2026-001",
    )


def test_refund_eligible_for_delivered_order():
    result = check_eligibility(create_order())

    assert result["eligible"] is True
    assert result["amount"] == "2499.00"
    assert result["currency"] == "INR"


@pytest.mark.parametrize(
    "condition",
    ["unused", "damaged", "defective", "wrong_item"],
)
def test_refund_eligible_for_allowed_item_conditions(condition):
    result = check_eligibility(
        create_order(item_condition=condition)
    )

    assert result["eligible"] is True


def test_refund_not_eligible_for_used_item():
    result = check_eligibility(
        create_order(item_condition="used")
    )

    assert result["eligible"] is False
    assert "used" in result["reason"].lower()


def test_refund_not_eligible_for_non_returnable_product():
    result = check_eligibility(
        create_order(is_returnable=False)
    )

    assert result["eligible"] is False
    assert "non-returnable" in result["reason"]


def test_refund_not_eligible_for_undelivered_order():
    result = check_eligibility(
        create_order(status="shipped")
    )

    assert result["eligible"] is False
    assert "delivery" in result["reason"].lower()


def test_refund_not_eligible_when_delivery_date_missing():
    order = create_order()
    order.delivered_at = None

    result = check_eligibility(order)

    assert result["eligible"] is False
    assert "unavailable" in result["reason"]


def test_refund_eligible_on_seventh_day():
    result = check_eligibility(
        create_order(
            delivered_at=datetime.now(UTC) - timedelta(days=7)
        )
    )

    assert result["eligible"] is True


def test_refund_not_eligible_after_seventh_day():
    result = check_eligibility(
        create_order(
            delivered_at=datetime.now(UTC) - timedelta(days=8)
        )
    )

    assert result["eligible"] is False
    assert "7-day" in result["reason"]


def test_refund_not_eligible_for_future_delivery_date():
    result = check_eligibility(
        create_order(
            delivered_at=datetime.now(UTC) + timedelta(days=1)
        )
    )

    assert result["eligible"] is False
    assert "future" in result["reason"]


def test_refund_not_eligible_when_order_not_found():
    result = check_eligibility(None)

    assert result["eligible"] is False
    assert "not found" in result["reason"]