from decimal import Decimal

from app.modules.orders.service import OrderService


class OrderTools:
    """Tools that allow the AI agent to retrieve customer order information."""

    def __init__(self, order_service: OrderService) -> None:
        self.order_service = order_service

    def get_order(
        self,
        customer_id: int,
        external_order_id: str,
    ) -> dict:
        """Retrieve an order belonging to a specific customer."""

        order = self.order_service.get_order(
            external_order_id=external_order_id,
            customer_id=customer_id,
        )

        if order is None:
            return {
                "success": False,
                "message": "Order not found for this customer.",
            }

        return {
            "success": True,
            "order": {
                "external_order_id": order.external_order_id,
                "status": order.status,
                "total_amount": str(Decimal(order.total_amount)),
                "currency": order.currency,
                "ordered_at": order.ordered_at.isoformat(),
            },
        }