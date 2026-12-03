from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.dependencies import get_current_user
from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.main import app
from app.modules.knowledge.answer_schemas import KnowledgeAnswerResponse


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


def test_unauthenticated_user_cannot_search_knowledge(client):
    response = client.post(
        "/api/v1/knowledge/search",
        json={"query": "How can I track my order?"},
    )

    assert response.status_code == 401


def test_unauthenticated_user_cannot_generate_knowledge_answer(client):
    response = client.post(
        "/api/v1/knowledge/answer",
        json={"query": "What is the refund policy?"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "role",
    ["customer", "support_agent", "support_lead"],
)
def test_authenticated_roles_can_search_knowledge(client, role):
    user = make_user(1, role)
    authenticate(client, user)

    expected_results = [
        {
            "article_id": "KB-SHIP-001",
            "title": "Order Tracking Guide",
            "category": "shipping",
            "section_title": "Track an Order",
            "content": "Use the tracking link to track your order.",
            "distance": 0.15,
        }
    ]

    with (
        patch("app.api.router.create_embedding_service"),
        patch(
            "app.api.router.KnowledgeRetrievalService"
        ) as retrieval_class,
    ):
        retrieval_class.return_value.search.return_value = expected_results

        response = client.post(
            "/api/v1/knowledge/search",
            json={"query": "How can I track my order?"},
        )

    assert response.status_code == 200
    assert response.json()[0]["article_id"] == "KB-SHIP-001"


@pytest.mark.parametrize(
    "role",
    ["customer", "support_agent", "support_lead"],
)
def test_authenticated_roles_can_generate_knowledge_answer(client, role):
    user = make_user(1, role)
    authenticate(client, user)

    expected_answer = KnowledgeAnswerResponse(
        answer="You can request a refund according to our refund policy.",
        citations=[],
    )

    with (
        patch("app.api.router.create_embedding_service"),
        patch("app.api.router.OllamaChatService"),
        patch(
            "app.api.router.KnowledgeAnswerService"
        ) as answer_class,
    ):
        answer_class.return_value.answer.return_value = expected_answer

        response = client.post(
            "/api/v1/knowledge/answer",
            json={"query": "What is the refund policy?"},
        )

    assert response.status_code == 200
    assert response.json()["answer"] == expected_answer.answer