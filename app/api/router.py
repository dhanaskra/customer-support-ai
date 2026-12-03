from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.infrastructure.llm.ollama import LLMError, OllamaChatService
from app.modules.agent.routes import agent_router
from app.modules.approvals.routes import approvals_router
from app.modules.knowledge.answer_schemas import (
    KnowledgeAnswerRequest,
    KnowledgeAnswerResponse,
)
from app.modules.knowledge.answer_service import KnowledgeAnswerService
from app.modules.knowledge.embeddings import (
    EmbeddingError,
    create_embedding_service,
)
from app.modules.knowledge.retrieval import KnowledgeRetrievalService
from app.modules.knowledge.schemas import (
    KnowledgeSearchRequest,
    KnowledgeSearchResult,
)
from app.modules.orders.routes import orders_router
from app.modules.refunds.routes import refunds_router
from app.modules.tickets.routes import tickets_router
from app.modules.users.routes import users_router

api_router = APIRouter()


@api_router.get("/health", tags=["Health"])
async def api_health_check():
    return {
        "status": "healthy",
        "version": "v1",
    }


@api_router.post(
    "/knowledge/search",
    response_model=list[KnowledgeSearchResult],
    tags=["Knowledge Base"],
)
def search_knowledge(
    request: KnowledgeSearchRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    try:
        embedding_service = create_embedding_service()

        retrieval_service = KnowledgeRetrievalService(
            db=db,
            embedding_service=embedding_service,
        )

        return retrieval_service.search(request)

    except EmbeddingError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Knowledge search embedding service is unavailable.",
        ) from exc


@api_router.post(
    "/knowledge/answer",
    response_model=KnowledgeAnswerResponse,
    tags=["Knowledge Base"],
)
def generate_knowledge_answer(
    request: KnowledgeAnswerRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    try:
        embedding_service = create_embedding_service()
        llm_service = OllamaChatService()

        answer_service = KnowledgeAnswerService(
            db=db,
            embedding_service=embedding_service,
            llm_service=llm_service,
        )

        return answer_service.answer(request)

    except EmbeddingError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Knowledge search embedding service is unavailable.",
        ) from exc

    except LLMError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI answer generation service is unavailable.",
        ) from exc


api_router.include_router(users_router)
api_router.include_router(tickets_router)
api_router.include_router(orders_router)
api_router.include_router(agent_router)
api_router.include_router(refunds_router)
api_router.include_router(approvals_router)