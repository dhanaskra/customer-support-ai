
from sqlalchemy.orm import Session

from app.modules.knowledge.embeddings import EmbeddingService
from app.modules.knowledge.repository import KnowledgeRepository
from app.modules.knowledge.schemas import (
    KnowledgeSearchRequest,
    KnowledgeSearchResult,
)

# Cosine distance: lower values indicate more relevant results.
# This is an initial retrieval cutoff to validate against real queries.
MAX_COSINE_DISTANCE = 0.35


class KnowledgeRetrievalService:
    """Retrieve relevant knowledge articles for customer questions."""

    def __init__(
        self,
        db: Session,
        embedding_service: EmbeddingService,
    ) -> None:
        self.repository = KnowledgeRepository(db)
        self.embedding_service = embedding_service

    def search(
        self,
        request: KnowledgeSearchRequest,
    ) -> list[KnowledgeSearchResult]:
        """Return only knowledge chunks within the relevance threshold."""

        query_embedding = self.embedding_service.embed_texts(
            [request.query]
        )[0]

        results = self.repository.search_similar_chunks(
            query_embedding=query_embedding,
            limit=request.limit,
            category=request.category,
        )

        return [
            result
            for result in results
            if result.distance <= MAX_COSINE_DISTANCE
        ]
