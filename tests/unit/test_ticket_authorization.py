
from datetime import UTC, datetime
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
    user = User(
        id=user_id,
        email=f"{role}{user_id}@example.com",
        full_name=f"Test {role}",
        role=role,
    )
    return user


def authenticate(client: TestClient, user: User) -> None:
    app.dependency_overrides[get_current_user] = lambda: user


def make_ticket(
    customer_id: int = 1,
    assigned_agent_id: int | None = None,
) -> MagicMock:
    ticket = MagicMock()
    ticket.id = 1
    ticket.customer_id = customer_id
    ticket.assigned_agent_id = assigned_agent_id
    ticket.order_id = None
    ticket.subject = "Test ticket"
    ticket.body = "This is a test ticket message."
    ticket.status = "new"
    ticket.intent = None
    ticket.urgency = None
    ticket.sentiment = None
    ticket.classification_reason = None
    ticket.draft_response = None
    ticket.created_at = datetime.now(UTC)
    ticket.updated_at = datetime.now(UTC)
    return ticket


def test_customer_can_view_own_ticket(client):
    customer = make_user(1, "customer")
    authenticate(client, customer)
    ticket = make_ticket(customer_id=1)

    with patch(
        "app.modules.tickets.routes.TicketService.get_ticket",
        return_value=ticket,
    ):
        response = client.get("/api/v1/tickets/1")

    assert response.status_code == 200


def test_customer_cannot_view_another_customers_ticket(client):
    customer = make_user(2, "customer")
    authenticate(client, customer)
    ticket = make_ticket(customer_id=1)

    with patch(
        "app.modules.tickets.routes.TicketService.get_ticket",
        return_value=ticket,
    ):
        response = client.get("/api/v1/tickets/1")

    assert response.status_code == 404


def test_agent_cannot_view_unassigned_ticket(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)
    ticket = make_ticket(customer_id=1, assigned_agent_id=None)

    with patch(
        "app.modules.tickets.routes.TicketService.get_ticket",
        return_value=ticket,
    ):
        response = client.get("/api/v1/tickets/1")

    assert response.status_code == 404


def test_agent_can_view_assigned_ticket(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)
    ticket = make_ticket(customer_id=1, assigned_agent_id=3)

    with patch(
        "app.modules.tickets.routes.TicketService.get_ticket",
        return_value=ticket,
    ):
        response = client.get("/api/v1/tickets/1")

    assert response.status_code == 200


def test_support_lead_can_view_any_ticket(client):
    lead = make_user(4, "support_lead")
    authenticate(client, lead)
    ticket = make_ticket(customer_id=1, assigned_agent_id=None)

    with patch(
        "app.modules.tickets.routes.TicketService.get_ticket",
        return_value=ticket,
    ):
        response = client.get("/api/v1/tickets/1")

    assert response.status_code == 200


def test_customer_cannot_classify_ticket(client):
    customer = make_user(1, "customer")
    authenticate(client, customer)

    response = client.post("/api/v1/tickets/1/classify")

    assert response.status_code == 403
def test_customer_can_create_ticket_for_own_order(client):
    customer = make_user(1, "customer")
    authenticate(client, customer)

    created_ticket = make_ticket(customer_id=1)
    created_ticket.id = 10
    created_ticket.order_id = 1

    with (
        patch(
            "app.modules.tickets.routes.TicketService.create_ticket",
            return_value=created_ticket,
        ) as mock_create,
    ):
        response = client.post(
            "/api/v1/tickets",
            json={
                "order_id": 1,
                "subject": "Order delivery issue",
                "body": "My order has not arrived.",
            },
        )

    assert response.status_code == 201
    assert mock_create.call_args.args[1].id == customer.id


def test_customer_cannot_create_ticket_for_another_customers_order(client):
    customer = make_user(2, "customer")
    authenticate(client, customer)

    with patch(
        "app.modules.tickets.routes.TicketService.create_ticket",
        side_effect=PermissionError(
            "You can only create tickets for your own orders."
        ),
    ):
        response = client.post(
            "/api/v1/tickets",
            json={
                "order_id": 1,
                "subject": "Order delivery issue",
                "body": "My order has not arrived.",
            },
        )

    assert response.status_code == 403


def test_support_agent_cannot_create_ticket(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    response = client.post(
        "/api/v1/tickets",
        json={
            "subject": "Order delivery issue",
            "body": "Customer needs help with delivery.",
        },
    )

    assert response.status_code == 403

def test_customer_list_is_filtered_by_authenticated_user(client):
    customer = make_user(2, "customer")
    authenticate(client, customer)

    with patch(
        "app.modules.tickets.routes.TicketService.list_tickets",
        return_value=[],
    ) as mock_list:
        response = client.get(
            "/api/v1/tickets",
            params={"customer_id": 1},
        )

        assert response.status_code == 200
    assert mock_list.call_args.kwargs["customer_id"] == 2
    assert "assigned_agent_id" not in mock_list.call_args.kwargs


def test_agent_list_is_filtered_by_assignment(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)

    with patch(
        "app.modules.tickets.routes.TicketService.list_tickets",
        return_value=[],
    ) as mock_list:
        response = client.get(
            "/api/v1/tickets",
        )

        assert response.status_code == 200
    assert mock_list.call_args.kwargs["assigned_agent_id"] == 3
    assert "customer_id" not in mock_list.call_args.kwargs


def test_support_lead_can_list_all_tickets(client):
    lead = make_user(4, "support_lead")
    authenticate(client, lead)

    with patch(
        "app.modules.tickets.routes.TicketService.list_tickets",
        return_value=[],
    ) as mock_list:
        response = client.get("/api/v1/tickets")

        assert response.status_code == 200
    assert "customer_id" not in mock_list.call_args.kwargs
    assert "assigned_agent_id" not in mock_list.call_args.kwargs

def test_assigned_agent_can_classify_ticket(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)
    ticket = make_ticket(customer_id=1, assigned_agent_id=3)

    with (
        patch(
            "app.modules.tickets.routes.TicketService.get_ticket",
            return_value=ticket,
        ),
        patch(
            "app.modules.tickets.routes.TicketClassificationService.classify_ticket",
            return_value={
    "ticket_id": 1,
    "intent": "shipping",
    "urgency": "high",
    "sentiment": "negative",
    "classification_reason": "Delivery is delayed.",
    "summary": "The customer reports a delayed delivery.",
    "recommended_action": "Check the shipment status and update the customer.",
},
        ),
    ):
        response = client.post("/api/v1/tickets/1/classify")

    assert response.status_code == 200


def test_agent_cannot_classify_unassigned_ticket(client):
    agent = make_user(3, "support_agent")
    authenticate(client, agent)
    ticket = make_ticket(customer_id=1, assigned_agent_id=None)

    with patch(
        "app.modules.tickets.routes.TicketService.get_ticket",
        return_value=ticket,
    ):
        response = client.post("/api/v1/tickets/1/classify")

    assert response.status_code == 404


def test_support_lead_can_classify_any_ticket(client):
    lead = make_user(4, "support_lead")
    authenticate(client, lead)
    ticket = make_ticket(customer_id=1, assigned_agent_id=None)

    with (
        patch(
            "app.modules.tickets.routes.TicketService.get_ticket",
            return_value=ticket,
        ),
        patch(
            "app.modules.tickets.routes.TicketClassificationService.classify_ticket",
            return_value={
    "ticket_id": 1,
    "intent": "shipping",
    "urgency": "high",
    "sentiment": "negative",
    "classification_reason": "Delivery is delayed.",
    "summary": "The customer reports a delayed delivery.",
    "recommended_action": "Check the shipment status and update the customer.",
},
        ),
    ):
        response = client.post("/api/v1/tickets/1/classify")

    assert response.status_code == 200        