
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.infrastructure.llm.ollama import LLMError
from app.modules.knowledge.embeddings import EmbeddingError
from app.modules.tickets.classification import TicketClassificationService
from app.modules.tickets.reply_service import TicketReplyService
from app.modules.tickets.schemas import (
    TicketClassificationResponse,
    TicketCreateRequest,
    TicketDraftResponse,
    TicketDraftUpdateRequest,
    TicketReplyApprovalResponse,
    TicketResponse,
)
from app.modules.tickets.service import TicketService

tickets_router = APIRouter(prefix="/tickets", tags=["Tickets"])


def ensure_ticket_access(ticket, current_user: User) -> None:
    """Ensure the user can access the requested ticket."""

    role = current_user.role.lower()

    if role == "support_lead":
        return

    if role == "customer" and ticket.customer_id == current_user.id:
        return

    if (
        role == "support_agent"
        and ticket.assigned_agent_id == current_user.id
    ):
        return

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Ticket not found.",
    )


def ensure_staff_role(current_user: User) -> None:
    """Restrict internal reply operations to support staff."""

    if current_user.role.lower() not in {
        "support_agent",
        "support_lead",
    }:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only support staff can manage reply drafts.",
        )


def get_authorized_ticket(
    ticket_id: int,
    db: Session,
    current_user: User,
):
    """Retrieve a ticket and enforce its access rules."""

    ticket = TicketService(db).get_ticket(ticket_id)

    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found.",
        )

    ensure_ticket_access(ticket, current_user)

    return ticket


@tickets_router.post(
    "",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_ticket(
    request: TicketCreateRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    service = TicketService(db)

    try:
        return service.create_ticket(request, current_user)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@tickets_router.get(
    "/{ticket_id}",
    response_model=TicketResponse,
)
def get_ticket(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    return get_authorized_ticket(ticket_id, db, current_user)


@tickets_router.get(
    "",
    response_model=list[TicketResponse],
)
def list_tickets(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    ticket_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    service = TicketService(db)
    role = current_user.role.lower()

    if role == "customer":
        return service.list_tickets(
            customer_id=current_user.id,
            status=ticket_status,
            limit=limit,
            offset=offset,
        )

    if role == "support_agent":
        return service.list_tickets(
            assigned_agent_id=current_user.id,
            status=ticket_status,
            limit=limit,
            offset=offset,
        )

    if role == "support_lead":
        return service.list_tickets(
            status=ticket_status,
            limit=limit,
            offset=offset,
        )

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to view tickets.",
    )


@tickets_router.post(
    "/{ticket_id}/classify",
    response_model=TicketClassificationResponse,
)
def classify_ticket(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    role = current_user.role.lower()

    if role not in {"support_agent", "support_lead"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to classify tickets.",
        )

    get_authorized_ticket(ticket_id, db, current_user)

    service = TicketClassificationService(db)

    try:
        return service.classify_ticket(ticket_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except LLMError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@tickets_router.post(
    "/{ticket_id}/draft-response",
    response_model=TicketDraftResponse,
)
def generate_ticket_draft(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    ensure_staff_role(current_user)
    get_authorized_ticket(ticket_id, db, current_user)

    service = TicketReplyService(db)

    try:
        ticket, citations = service.generate_draft(
            ticket_id=ticket_id,
            current_user=current_user,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except (LLMError, EmbeddingError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    return TicketDraftResponse(
        ticket_id=ticket.id,
        draft_response=ticket.draft_response,
        citations=citations,
    )


@tickets_router.put(
    "/{ticket_id}/draft-response",
    response_model=TicketResponse,
)
def update_ticket_draft(
    ticket_id: int,
    request: TicketDraftUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    ensure_staff_role(current_user)
    get_authorized_ticket(ticket_id, db, current_user)

    service = TicketReplyService(db)

    try:
        return service.update_draft(
            ticket_id=ticket_id,
            draft_response=request.draft_response,
            current_user=current_user,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@tickets_router.post(
    "/{ticket_id}/approve-response",
    response_model=TicketReplyApprovalResponse,
)
def approve_ticket_draft(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    ensure_staff_role(current_user)
    get_authorized_ticket(ticket_id, db, current_user)

    service = TicketReplyService(db)

    try:
        ticket = service.approve_draft(
            ticket_id=ticket_id,
            current_user=current_user,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return TicketReplyApprovalResponse(
        ticket_id=ticket.id,
        approved=True,
        sent=False,
        message=(
            "Reply draft approved and recorded. "
            "It has not been sent to the customer."
        ),
    )
