
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.dependencies import get_current_user
from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.main import app


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = lambda: MagicMock()
    yield TestClient(app)
    app.dependency_overrides.clear()


def make_user(user_id: int, role: str) -> User:
    return User(
        id=user_id,
        email=f"{role}{user_id}@example.com",
        full_name=f"Test {role}",
        role=role,
    )


def authenticate(client: TestClient, user: User) -> None:
    app.dependency_overrides[get_current_user] = lambda: user


def make_order(customer_id: int = 1) -> MagicMock:
    order = MagicMock()
    order.id = 1
    order.external_order_id = "ORD-2026-001"
    order.customer_id = customer_id
    order.status = "delivered"
    order.total_amount = Decimal("2499.00")
    order.currency = "INR"
    order.ordered_at = datetime.now(UTC)

    order.delivered_at = datetime.now(UTC)
    order.item_condition = "unused"
    order.is_returnable = True
    return order


def test_customer_can_view_own_order(client):
    customer = make_user(1, "customer")
    authenticate(client, customer)

    with patch(
        "app.modules.orders.routes.OrderService.get_order",
        return_value=make_order(customer_id=1),
    ) as mock_get:
        response = client.get("/api/v1/orders/1")

    assert response.status_code == 200
    mock_get.assert_called_once_with(order_id=1, customer_id=1)


def test_customer_cannot_view_another_customers_order(client):
    customer = make_user(2, "customer")
    authenticate(client, customer)

    with patch(
        "app.modules.orders.routes.OrderService.get_order",
        return_value=None,
    ) as mock_get:
        response = client.get("/api/v1/orders/1")

    assert response.status_code == 404
    mock_get.assert_called_once_with(order_id=1, customer_id=2)


def test_agent_can_view_order_linked_to_assigned_ticket(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    with patch(
        "app.modules.orders.routes.OrderService.get_agent_order",
        return_value=make_order(),
    ) as mock_get:
        response = client.get("/api/v1/orders/1")

    assert response.status_code == 200
    mock_get.assert_called_once_with(order_id=1, agent_id=3)


def test_agent_cannot_view_unassigned_order(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    with patch(
        "app.modules.orders.routes.OrderService.get_agent_order",
        return_value=None,
    ) as mock_get:
        response = client.get("/api/v1/orders/1")

    assert response.status_code == 404
    mock_get.assert_called_once_with(order_id=1, agent_id=3)


def test_support_lead_can_view_any_order(client):
    lead = make_user(4, "support_lead")
    authenticate(client, lead)

    with patch(
        "app.modules.orders.routes.OrderService.get_order",
        return_value=make_order(),
    ) as mock_get:
        response = client.get("/api/v1/orders/1")

    assert response.status_code == 200
    mock_get.assert_called_once_with(order_id=1)


def test_customer_order_list_uses_authenticated_user(client):
    customer = make_user(2, "customer")
    authenticate(client, customer)

    with patch(
        "app.modules.orders.routes.OrderService.get_customer_orders",
        return_value=[],
    ) as mock_list:
        response = client.get("/api/v1/orders")

    assert response.status_code == 200
    mock_list.assert_called_once_with(2)


def test_agent_order_list_uses_authenticated_user(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    with patch(
        "app.modules.orders.routes.OrderService.get_agent_orders",
        return_value=[],
    ) as mock_list:
        response = client.get("/api/v1/orders")

    assert response.status_code == 200
    mock_list.assert_called_once_with(3)


def test_support_lead_can_list_all_orders(client):
    lead = make_user(4, "support_lead")
    authenticate(client, lead)

    with patch(
        "app.modules.orders.routes.OrderService.get_all_orders",
        return_value=[],
    ) as mock_list:
        response = client.get("/api/v1/orders")

    assert response.status_code == 200
    mock_list.assert_called_once_with()


def test_customer_cannot_create_order(client):
    customer = make_user(1, "customer")
    authenticate(client, customer)

    response = client.post(
        "/api/v1/orders",
        json={
            "external_order_id": "ORD-NEW-001",
            "customer_id": 1,
            "status": "placed",
            "total_amount": "1000.00",
            "currency": "INR",
            "ordered_at": datetime.now(UTC).isoformat(),
        },
    )

    assert response.status_code == 403


def test_agent_cannot_create_order(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    response = client.post(
        "/api/v1/orders",
        json={
            "external_order_id": "ORD-NEW-001",
            "customer_id": 1,
            "status": "placed",
            "total_amount": "1000.00",
            "currency": "INR",
            "ordered_at": datetime.now(UTC).isoformat(),
        },
    )

    assert response.status_code == 403


def test_support_lead_can_create_order(client):
    lead = make_user(4, "support_lead")
    authenticate(client, lead)

    with patch(
        "app.modules.orders.routes.OrderService.create_order",
        return_value=make_order(),
    ) as mock_create:
        response = client.post(
            "/api/v1/orders",
            json={
                "external_order_id": "ORD-NEW-001",
                "customer_id": 1,
                "status": "placed",
                "total_amount": "1000.00",
                "currency": "INR",
                "ordered_at": datetime.now(UTC).isoformat(),
            },
        )

    assert response.status_code == 201
    mock_create.assert_called_once()
