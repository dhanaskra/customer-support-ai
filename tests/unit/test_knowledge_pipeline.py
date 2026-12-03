
from app.modules.knowledge.chunking import ChunkingConfig
from app.modules.knowledge.embeddings import EmbeddingService
from app.modules.knowledge.pipeline import create_embedded_chunks


class FakeEmbeddingProvider:
    """Mock embedding provider for pipeline testing."""

    def __init__(self):
        self.calls = []

    def embed_batch(self, texts, dimensions):
        self.calls.append(list(texts))

        return [
            [0.1, 0.2, 0.3]
            for _ in texts
        ]


def test_create_embedded_chunks():
    provider = FakeEmbeddingProvider()

    embedding_service = EmbeddingService(
        provider=provider,
        dimensions=3,
        batch_size=10,
    )

    content = """
# Shipping

Customers can track their shipping orders.

# Refunds

Customers can request refunds according to the refund policy.
"""

    config = ChunkingConfig(
        min_tokens=1,
        target_tokens=300,
        max_tokens=500,
        similarity_threshold=0.75,
    )

    result = create_embedded_chunks(
        content=content,
        embedding_service=embedding_service,
        config=config,
    )

    assert len(result) == 2

    assert result[0].section_title == "Shipping"
    assert result[1].section_title == "Refunds"

    assert result[0].chunk_index == 0
    assert result[1].chunk_index == 1

    assert len(result[0].embedding) == 3
    assert len(result[1].embedding) == 3

    # Two-section level paragraph embedding call.
    # One final chunk embedding call.
    assert len(provider.calls) == 3


def test_create_embedded_chunks_empty_content():
    provider = FakeEmbeddingProvider()

    embedding_service = EmbeddingService(
        provider=provider,
        dimensions=3,
    )

    result = create_embedded_chunks(
        content="   ",
        embedding_service=embedding_service,
    )

    assert result == []
    assert provider.calls == []
