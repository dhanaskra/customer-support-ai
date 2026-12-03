
from sqlalchemy.orm import Session

from app.infrastructure.llm.ollama import OllamaChatService
from app.modules.knowledge.answer_schemas import (
    KnowledgeAnswerRequest,
    KnowledgeAnswerResponse,
    KnowledgeCitation,
)
from app.modules.knowledge.embeddings import EmbeddingService
from app.modules.knowledge.retrieval import KnowledgeRetrievalService
from app.modules.knowledge.schemas import KnowledgeSearchRequest


class KnowledgeAnswerService:
    """Generate customer answers grounded in retrieved knowledge."""

    SYSTEM_PROMPT = """
You are a professional e-commerce customer support assistant.

Rules:
1. Answer using only the supplied knowledge.
2. Never invent order details, policies, timelines, or procedures.
3. If the knowledge does not contain enough information, clearly say so.
4. Keep the answer simple, polite, and customer-friendly.
5. Do not reveal internal reasoning or analysis.
6. Add source references such as [1] or [2] when using the supplied sections.
7. Return only the final customer-facing answer.
"""

    def __init__(
        self,
        db: Session,
        embedding_service: EmbeddingService,
        llm_service: OllamaChatService,
    ) -> None:
        self.retrieval_service = KnowledgeRetrievalService(
            db=db,
            embedding_service=embedding_service,
        )
        self.llm_service = llm_service

    def answer(
        self,
        request: KnowledgeAnswerRequest,
    ) -> KnowledgeAnswerResponse:
        """Retrieve relevant knowledge and generate a grounded answer."""

        search_request = KnowledgeSearchRequest(
            query=request.query,
            limit=request.limit,
            category=request.category,
        )

        results = self.retrieval_service.search(search_request)

        if not results:
            return KnowledgeAnswerResponse(
                answer=(
                    "I couldn't find enough information in our help articles "
                    "to answer your question. I'll need a support agent to "
                    "review your request."
                ),
                citations=[],
            )

        context_sections = []

        for index, result in enumerate(results, start=1):
            context_sections.append(
                f"""
[{index}]
Article ID: {result.article_id}
Title: {result.title}
Category: {result.category}
Section: {result.section_title or "General"}
Content:
{result.content}
"""
            )

        context = "\n".join(context_sections)

        user_prompt = f"""
Knowledge base information:

{context}

Customer question:
{request.query}

Write a helpful answer based only on the knowledge above.
Include the relevant source reference numbers in square brackets.
If the information is insufficient, say that a support agent needs to review it.
"""

        generated_answer = self.llm_service.generate(
            system_prompt=self.SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

        citations = [
            KnowledgeCitation(
                article_id=result.article_id,
                title=result.title,
                category=result.category,
                section_title=result.section_title,
            )
            for result in results
        ]

        return KnowledgeAnswerResponse(
            answer=generated_answer,
            citations=citations,
        )
