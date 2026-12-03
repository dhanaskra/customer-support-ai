
from decimal import Decimal
from types import SimpleNamespace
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


def make_refund() -> SimpleNamespace:
    return SimpleNamespace(
        id=1,
        ticket_id=10,
        order_id=20,
        requested_by=1,
        amount=Decimal("2499.00"),
        status="pending",
        decision_note="Refund request submitted.",
    )


def make_approval() -> SimpleNamespace:
    return SimpleNamespace(
        id=1,
        action_type="refund",
        entity_type="refund_request",
        entity_id="1",
        requested_by=1,
        decided_by=3,
        status="approved",
        decision_note="Refund approved.",
    )


def test_customer_can_submit_refund_request(client):
    customer = make_user(1, "customer")
    authenticate(client, customer)

    refund = make_refund()

    with patch(
        "app.modules.refunds.routes.RefundService.create_refund_request",
        return_value=refund,
    ) as mock_create:
        response = client.post(
            "/api/v1/refunds/",
            json={
                "ticket_id": 10,
                "order_id": 20,
            },
        )

    assert response.status_code == 201
    assert response.json()["requested_by"] == 1
    mock_create.assert_called_once()

    request_arg, user_arg = mock_create.call_args.args
    assert request_arg.ticket_id == 10
    assert request_arg.order_id == 20
    assert user_arg.id == 1


def test_agent_cannot_submit_refund_request(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    with patch(
        "app.modules.refunds.routes.RefundService.create_refund_request",
    ) as mock_create:
        response = client.post(
            "/api/v1/refunds/",
            json={
                "ticket_id": 10,
                "order_id": 20,
            },
        )

    assert response.status_code == 403
    mock_create.assert_not_called()


def test_customer_can_view_own_order_refund_history(client):
    customer = make_user(1, "customer")
    authenticate(client, customer)

    with patch(
        "app.modules.refunds.routes.RefundService.get_order_refund_history",
        return_value=[make_refund()],
    ) as mock_history:
        response = client.get("/api/v1/refunds/orders/20/history")

    assert response.status_code == 200
    assert len(response.json()) == 1
    mock_history.assert_called_once_with(20, customer)


def test_customer_cannot_view_another_customers_refund_history(client):
    customer = make_user(2, "customer")
    authenticate(client, customer)

    with patch(
        "app.modules.refunds.routes.RefundService.get_order_refund_history",
        return_value=None,
    ) as mock_history:
        response = client.get("/api/v1/refunds/orders/20/history")

    assert response.status_code == 404
    mock_history.assert_called_once_with(20, customer)


def test_agent_can_view_assigned_order_refund_history(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    with patch(
        "app.modules.refunds.routes.RefundService.get_order_refund_history",
        return_value=[make_refund()],
    ) as mock_history:
        response = client.get("/api/v1/refunds/orders/20/history")

    assert response.status_code == 200
    assert len(response.json()) == 1
    mock_history.assert_called_once_with(20, agent)


def test_agent_cannot_view_unassigned_order_refund_history(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    with patch(
        "app.modules.refunds.routes.RefundService.get_order_refund_history",
        return_value=None,
    ) as mock_history:
        response = client.get("/api/v1/refunds/orders/20/history")

    assert response.status_code == 404
    mock_history.assert_called_once_with(20, agent)


def test_agent_can_view_refund_for_assigned_ticket(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    with patch(
        "app.modules.refunds.routes.RefundService.get_refund_request",
        return_value=make_refund(),
    ) as mock_get:
        response = client.get("/api/v1/refunds/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1
    mock_get.assert_called_once_with(1, agent)


def test_agent_cannot_view_refund_for_unassigned_ticket(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    with patch(
        "app.modules.refunds.routes.RefundService.get_refund_request",
        return_value=None,
    ) as mock_get:
        response = client.get("/api/v1/refunds/1")

    assert response.status_code == 404
    mock_get.assert_called_once_with(1, agent)


def test_customer_cannot_review_refund(client):
    customer = make_user(1, "customer")
    authenticate(client, customer)

    with patch(
        "app.modules.approvals.routes.ApprovalService.review_refund",
    ) as mock_review:
        response = client.post(
            "/api/v1/approvals/refunds/1/review",
            json={
                "decision": "approved",
                "decision_note": "Approved.",
            },
        )

    assert response.status_code == 403
    mock_review.assert_not_called()


def test_agent_can_review_assigned_ticket_refund(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    with patch(
        "app.modules.approvals.routes.ApprovalService.review_refund",
        return_value=make_approval(),
    ) as mock_review:
        response = client.post(
            "/api/v1/approvals/refunds/1/review",
            json={
                "decision": "approved",
                "decision_note": "Refund approved.",
            },
        )

    assert response.status_code == 200
    assert response.json()["status"] == "approved"

    mock_review.assert_called_once()
    assert mock_review.call_args.kwargs["refund_id"] == 1
    assert mock_review.call_args.kwargs["reviewer"].id == 3


def test_agent_cannot_review_unassigned_ticket_refund(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    with patch(
        "app.modules.approvals.routes.ApprovalService.review_refund",
        side_effect=PermissionError(
            "Support agents can only review refunds for tickets assigned to them."
        ),
    ) as mock_review:
        response = client.post(
            "/api/v1/approvals/refunds/1/review",
            json={
                "decision": "approved",
            },
        )

    assert response.status_code == 403
    assert "assigned to them" in response.json()["detail"]
    mock_review.assert_called_once()


def test_support_lead_can_review_refund(client):
    lead = make_user(4, "support_lead")
    authenticate(client, lead)

    with patch(
        "app.modules.approvals.routes.ApprovalService.review_refund",
        return_value=make_approval(),
    ) as mock_review:
        response = client.post(
            "/api/v1/approvals/refunds/1/review",
            json={
                "decision": "approved",
                "decision_note": "Approved by support lead.",
            },
        )

    assert response.status_code == 200
    mock_review.assert_called_once()
    assert mock_review.call_args.kwargs["reviewer"].id == 4
