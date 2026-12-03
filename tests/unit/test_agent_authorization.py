from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.dependencies import get_current_user
from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.main import app
from app.modules.agent.schemas import AgentResponse


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = lambda: None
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


def test_unauthenticated_user_cannot_access_agent(client):
    response = client.post(
        "/api/v1/agent/chat",
        json={"message": "Where is my order?"},
    )

    assert response.status_code == 401


def test_customer_can_use_agent(client):
    customer = make_user(1, "customer")
    authenticate(client, customer)

    expected_response = AgentResponse(
        message="Your order is currently delivered.",
        tool_used="get_order",
    )

    with patch(
        "app.modules.agent.routes.AgentOrchestrator"
    ) as mock_orchestrator:
        mock_orchestrator.return_value.handle_message.return_value = (
            expected_response
        )

        response = client.post(
            "/api/v1/agent/chat",
            json={"message": "Where is my order?"},
        )

    assert response.status_code == 200
    assert response.json()["message"] == expected_response.message

    mock_orchestrator.return_value.handle_message.assert_called_once_with(
        customer_id=1,
        message="Where is my order?",
    )


def test_agent_cannot_use_customer_ai_agent(client):
    support_agent = make_user(3, "support_agent")
    authenticate(client, support_agent)

    with patch(
        "app.modules.agent.routes.AgentOrchestrator"
    ) as mock_orchestrator:
        response = client.post(
            "/api/v1/agent/chat",
            json={"message": "Where is my order?"},
        )

    assert response.status_code == 403
    mock_orchestrator.assert_not_called()


def test_support_lead_cannot_use_customer_ai_agent(client):
    support_lead = make_user(4, "support_lead")
    authenticate(client, support_lead)

    with patch(
        "app.modules.agent.routes.AgentOrchestrator"
    ) as mock_orchestrator:
        response = client.post(
            "/api/v1/agent/chat",
            json={"message": "Where is my order?"},
        )

    assert response.status_code == 403
    mock_orchestrator.assert_not_called()


def test_customer_cannot_override_identity_with_request_body(client):
    customer = make_user(1, "customer")
    authenticate(client, customer)

    with patch(
        "app.modules.agent.routes.AgentOrchestrator"
    ) as mock_orchestrator:
        mock_orchestrator.return_value.handle_message.return_value = (
            AgentResponse(message="Order not found.")
        )

        response = client.post(
            "/api/v1/agent/chat",
            json={
                "customer_id": 2,
                "message": "Where is my order?",
            },
        )

    assert response.status_code == 200

    mock_orchestrator.return_value.handle_message.assert_called_once_with(
        customer_id=1,
        message="Where is my order?",
    )