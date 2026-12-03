from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import MagicMock

from app.modules.agent.order_tools import OrderTools


def test_get_order_success():
    order_service = MagicMock()

    order = MagicMock()
    order.external_order_id = "ORD-2026-001"
    order.status = "shipped"
    order.total_amount = Decimal("2499.00")
    order.currency = "INR"
    order.ordered_at = datetime(2026, 11, 29, tzinfo=UTC)

    order_service.get_order.return_value = order

    tools = OrderTools(order_service)

    result = tools.get_order(
        customer_id=1,
        external_order_id="ORD-2026-001",
    )

    assert result["success"] is True
    assert result["order"]["external_order_id"] == "ORD-2026-001"
    assert result["order"]["status"] == "shipped"
    assert result["order"]["total_amount"] == "2499.00"

    order_service.get_order.assert_called_once_with(
        external_order_id="ORD-2026-001",
        customer_id=1,
    )


def test_get_order_not_found():
    order_service = MagicMock()
    order_service.get_order.return_value = None

    tools = OrderTools(order_service)

    result = tools.get_order(
        customer_id=2,
        external_order_id="ORD-2026-001",
    )

    assert result["success"] is False
    assert result["message"] == "Order not found for this customer."