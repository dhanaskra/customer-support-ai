
from unittest.mock import MagicMock, patch

from app.modules.knowledge.embeddings import EmbeddingService
from app.modules.knowledge.retrieval import KnowledgeRetrievalService
from app.modules.knowledge.schemas import (
    KnowledgeSearchRequest,
    KnowledgeSearchResult,
)


def test_search_generates_embedding_and_returns_results():
    db = MagicMock()
    provider = MagicMock()
    provider.embed_batch.return_value = [[0.1] * 1536]

    embedding_service = EmbeddingService(
        provider=provider,
        dimensions=1536,
    )

    expected_result = [
        KnowledgeSearchResult(
            article_id="KB-SHIP-001",
            title="Order Tracking Guide",
            category="shipping",
            section_title="How to Track an Order",
            content="Customers can track their orders using the tracking link.",
            distance=0.15,
        )
    ]

    with patch(
        "app.modules.knowledge.retrieval.KnowledgeRepository"
    ) as repository_class:
        repository = repository_class.return_value
        repository.search_similar_chunks.return_value = expected_result

        service = KnowledgeRetrievalService(
            db=db,
            embedding_service=embedding_service,
        )

        request = KnowledgeSearchRequest(
            query="Where can I track my order?",
            limit=5,
            category="shipping",
        )

        results = service.search(request)

        assert results == expected_result

        repository.search_similar_chunks.assert_called_once_with(
            query_embedding=[0.1] * 1536,
            limit=5,
            category="shipping",
        )

        provider.embed_batch.assert_called_once()

def test_search_filters_irrelevant_chunks_by_distance():
    db = MagicMock()
    provider = MagicMock()
    provider.embed_batch.return_value = [[0.1] * 1536]

    embedding_service = EmbeddingService(
        provider=provider,
        dimensions=1536,
    )

    relevant = KnowledgeSearchResult(
        article_id="KB-SHIP-001",
        title="Order Tracking Guide",
        category="shipping",
        section_title="Tracking",
        content="Use the tracking link to check your order.",
        distance=0.15,
    )

    irrelevant = KnowledgeSearchResult(
        article_id="KB-PAY-001",
        title="Payment Guide",
        category="payments",
        section_title="Payment methods",
        content="Information about payment methods.",
        distance=0.65,
    )

    with patch(
        "app.modules.knowledge.retrieval.KnowledgeRepository"
    ) as repository_class:
        repository = repository_class.return_value
        repository.search_similar_chunks.return_value = [
            relevant,
            irrelevant,
        ]

        service = KnowledgeRetrievalService(
            db=db,
            embedding_service=embedding_service,
        )

        results = service.search(
            KnowledgeSearchRequest(query="Where is my order?")
        )

    assert results == [relevant]
