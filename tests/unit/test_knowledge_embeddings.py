
import pytest

from app.modules.knowledge.embeddings import (
    EmbeddingError,
    EmbeddingService,
)


class FakeEmbeddingProvider:
    """Mock provider for testing without API calls."""

    def __init__(self, dimensions: int = 3):
        self.dimensions = dimensions
        self.calls = []

    def embed_batch(self, texts, dimensions):
        self.calls.append(list(texts))

        return [
            [0.1] * self.dimensions
            for _ in texts
        ]


def test_embed_texts_success():
    provider = FakeEmbeddingProvider(dimensions=3)
    service = EmbeddingService(provider, dimensions=3)

    result = service.embed_texts([
        "Order tracking",
        "Refund policy",
    ])

    assert len(result) == 2
    assert len(result[0]) == 3
    assert len(result[1]) == 3


def test_embed_texts_batch_processing():
    provider = FakeEmbeddingProvider(dimensions=3)

    service = EmbeddingService(
        provider,
        dimensions=3,
        batch_size=2,
    )

    result = service.embed_texts([
        "Article one",
        "Article two",
        "Article three",
        "Article four",
        "Article five",
    ])

    assert len(result) == 5
    assert len(provider.calls) == 3
    assert len(provider.calls[0]) == 2
    assert len(provider.calls[1]) == 2
    assert len(provider.calls[2]) == 1


def test_embed_texts_empty_input():
    provider = FakeEmbeddingProvider(dimensions=3)
    service = EmbeddingService(provider, dimensions=3)

    assert service.embed_texts([]) == []
    assert provider.calls == []


def test_embed_texts_rejects_empty_string():
    provider = FakeEmbeddingProvider(dimensions=3)
    service = EmbeddingService(provider, dimensions=3)

    with pytest.raises(ValueError, match="cannot be empty"):
        service.embed_texts(["Order tracking", " "])


def test_embed_texts_rejects_wrong_dimensions():
    provider = FakeEmbeddingProvider(dimensions=2)
    service = EmbeddingService(provider, dimensions=3)

    with pytest.raises(EmbeddingError, match="Expected 3 dimensions"):
        service.embed_texts(["Order tracking"])


def test_embed_texts_rejects_wrong_embedding_count():
    class InvalidProvider:
        def embed_batch(self, texts, dimensions):
            return []

    service = EmbeddingService(
        InvalidProvider(),
        dimensions=3,
    )

    with pytest.raises(
        EmbeddingError,
        match="incorrect number of vectors",
    ):
        service.embed_texts(["Order tracking"])
