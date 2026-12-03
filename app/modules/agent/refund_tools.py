from datetime import UTC, datetime

from app.modules.orders.service import OrderService


class RefundTools:
    """Check whether a customer's order is eligible for a refund."""

    RETURN_WINDOW_DAYS = 7

    ELIGIBLE_CONDITIONS = {
        "unused",
        "damaged",
        "defective",
        "wrong_item",
    }

    def __init__(self, order_service: OrderService) -> None:
        self.order_service = order_service

    def check_refund_eligibility(
        self,
        customer_id: int,
        external_order_id: str,
    ) -> dict:
        """Check refund eligibility using the demo return policy."""

        order = self.order_service.get_order(
            external_order_id=external_order_id,
            customer_id=customer_id,
        )

        if order is None:
            return {
                "eligible": False,
                "reason": "Order not found for this customer.",
            }

        if order.status.lower() != "delivered":
            return {
                "eligible": False,
                "reason": "Returns are accepted only after order delivery.",
            }

        if order.delivered_at is None:
            return {
                "eligible": False,
                "reason": "Delivery date is unavailable. Manual verification is required.",
            }

        if not order.is_returnable:
            return {
                "eligible": False,
                "reason": "This product is marked as non-returnable.",
            }

        item_condition = order.item_condition.strip().lower()

        if item_condition not in self.ELIGIBLE_CONDITIONS:
            return {
                "eligible": False,
                "reason": "Used items are not eligible for returns.",
            }

        delivered_at = order.delivered_at

        if delivered_at.tzinfo is None:
            delivered_at = delivered_at.replace(tzinfo=UTC)
        else:
            delivered_at = delivered_at.astimezone(UTC)

        days_since_delivery = (
            datetime.now(UTC).date() - delivered_at.date()
        ).days

        if days_since_delivery < 0:
            return {
                "eligible": False,
                "reason": "Delivery date is in the future. Manual verification is required.",
            }

        if days_since_delivery > self.RETURN_WINDOW_DAYS:
            return {
                "eligible": False,
                "reason": "The 7-day return window has expired.",
            }

        return {
            "eligible": True,
            "reason": "The order meets the demo refund eligibility rules.",
            "external_order_id": order.external_order_id,
            "amount": str(order.total_amount),
            "currency": order.currency,
        }