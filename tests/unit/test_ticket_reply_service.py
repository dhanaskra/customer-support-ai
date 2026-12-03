
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.modules.tickets.reply_service import TicketReplyService


def build_service():
    db = MagicMock()

    ticket = SimpleNamespace(
        id=1,
        customer_id=10,
        assigned_agent_id=20,
        subject="Where is my order?",
        body="My order has not arrived yet.",
        draft_response=None,
    )

    user = SimpleNamespace(id=20, role="support_agent")

    with (
        patch(
            "app.modules.tickets.reply_service.create_embedding_service",
            return_value=MagicMock(),
        ),
        patch(
            "app.modules.tickets.reply_service.TicketRepository"
        ) as repository_class,
        patch(
            "app.modules.tickets.reply_service.KnowledgeRetrievalService"
        ),
        patch(
            "app.modules.tickets.reply_service.OllamaChatService"
        ),
    ):
        repository = repository_class.return_value
        repository.get_by_id.return_value = ticket

        service = TicketReplyService(db)

    return service, db, ticket, user


@patch("app.modules.tickets.reply_service.record_audit_event")
def test_generate_draft_saves_reply_and_audit_event(mock_audit):
    service, db, ticket, user = build_service()

    service.retrieval.search.return_value = [
        SimpleNamespace(
            article_id="shipping-001",
            title="Shipping Policy",
            category="shipping",
            section_title="Delivery delays",
            content="Customers can contact support about delayed orders.",
            distance=0.1,
        )
    ]

    service.llm.generate.return_value = (
        "Thank you for contacting us. We will review your delivery concern."
    )

    updated_ticket, citations = service.generate_draft(1, user)

    assert updated_ticket is ticket
    assert ticket.draft_response.startswith("Thank you")
    assert len(citations) == 1
    assert citations[0].article_id == "shipping-001"

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(ticket)
    mock_audit.assert_called_once()


@patch("app.modules.tickets.reply_service.record_audit_event")
def test_generate_draft_without_articles_still_creates_safe_draft(
    mock_audit,
):
    service, db, ticket, user = build_service()

    service.retrieval.search.return_value = []
    service.llm.generate.return_value = (
        "Thank you for contacting us. Our support team will review this."
    )

    updated_ticket, citations = service.generate_draft(1, user)

    assert updated_ticket.draft_response.startswith("Thank you")
    assert citations == []

    db.commit.assert_called_once()
    mock_audit.assert_called_once()


@patch("app.modules.tickets.reply_service.record_audit_event")
def test_update_draft_saves_agent_edited_reply(mock_audit):
    service, db, ticket, user = build_service()

    updated_ticket = service.update_draft(
        ticket_id=1,
        draft_response="  Updated reply for the customer.  ",
        current_user=user,
    )

    assert updated_ticket is ticket
    assert ticket.draft_response == "Updated reply for the customer."

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(ticket)
    mock_audit.assert_called_once()


@patch("app.modules.tickets.reply_service.record_audit_event")
def test_approve_draft_records_approval_without_sending(mock_audit):
    service, db, ticket, user = build_service()
    ticket.draft_response = "Approved customer reply."

    approved_ticket = service.approve_draft(1, user)

    assert approved_ticket is ticket

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(ticket)

    audit_details = mock_audit.call_args.kwargs["details"]

    assert audit_details["delivery_status"] == "not_sent"
    mock_audit.assert_called_once()


def test_approve_draft_without_existing_draft_fails():
    service, _, ticket, user = build_service()
    ticket.draft_response = None

    try:
        service.approve_draft(1, user)
    except ValueError as exc:
        assert str(exc) == "There is no reply draft to approve."
    else:
        raise AssertionError("Expected approval without a draft to fail.")
