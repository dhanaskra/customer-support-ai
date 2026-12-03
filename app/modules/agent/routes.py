from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.infrastructure.database.models import User
from app.infrastructure.database.session import get_db
from app.infrastructure.llm.ollama import LLMError
from app.modules.agent.orchestrator import AgentOrchestrator
from app.modules.agent.schemas import AgentRequest, AgentResponse

agent_router = APIRouter(prefix="/agent", tags=["AI Agent"])


@agent_router.post("/chat", response_model=AgentResponse)
def chat_with_agent(
    request: AgentRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    if current_user.role.lower() != "customer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only customers can use the AI support agent.",
        )

    orchestrator = AgentOrchestrator(db)

    try:
        return orchestrator.handle_message(
            customer_id=current_user.id,
            message=request.message,
        )
    except LLMError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI support agent is temporarily unavailable.",
        ) from exc