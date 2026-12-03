
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.modules.knowledge import ingestion
from app.modules.knowledge.repository import KnowledgeRepository
from app.modules.knowledge.schemas import KnowledgeDocumentInput


class MockEmbeddingProvider:
    """Generate fake embeddings without calling an external API."""

    def embed_batch(self, texts, dimensions):
        return [
            [0.1] * dimensions
            for _ in texts
        ]

@pytest.fixture
def setup_ingestion(tmp_path, monkeypatch):
    """Prepare mocked dependencies for ingestion tests."""

    knowledge_base = tmp_path / "knowledge_base"
    knowledge_base.mkdir()

    article_path = knowledge_base / "article.md"
    article_path.write_text("# Test Article\n\nTest content.")

    document = KnowledgeDocumentInput(
        article_id="KB-TEST-001",
        title="Test Article",
        category="testing",
        content="# Test Article\n\nTest content.",
        source_path="article.md",
        checksum="a" * 64,
        metadata={},
    )

    db = MagicMock()
    db.scalar.return_value = None

    saved_documents = []

    monkeypatch.setattr(
        ingestion,
        "load_markdown_document",
        lambda file_path, root_path: document,
    )

    monkeypatch.setattr(
        KnowledgeRepository,
        "save_document_chunks",
        lambda self, document, chunks: saved_documents.append(
            (document, chunks)
        ) or len(chunks),
    )

    monkeypatch.setattr(
        ingestion,
        "create_embedded_chunks",
        lambda content, embedding_service: [SimpleNamespace(
            section_title="Test",
            content="Test content",
            chunk_index=0,
            token_count=2,
            embedding=[0.1, 0.2],
        )],
    )

    fake_embedding_service = MagicMock()

    monkeypatch.setattr(
        ingestion,
        "create_embedding_service",
        lambda: fake_embedding_service,
    )

    return {
        "db": db,
        "knowledge_base": knowledge_base,
        "document": document,
        "saved_documents": saved_documents,
        "embedding_service": fake_embedding_service,
        "monkeypatch": monkeypatch,
    }


def test_ingestion_creates_new_document(setup_ingestion):
    """New articles should generate chunks and be saved."""

    context = setup_ingestion

    context["monkeypatch"].setattr(
        KnowledgeRepository,
        "get_document_by_source_path",
        lambda self, source_path: None,
    )

    result = ingestion.ingest_knowledge_base(
        db=context["db"],
        knowledge_base_path=context["knowledge_base"],
    )

    assert result.discovered == 1
    assert result.created == 1
    assert result.updated == 0
    assert result.failed == 0
    assert len(context["saved_documents"]) == 1


def test_ingestion_skips_unchanged_document_with_chunks(setup_ingestion):
    """Unchanged articles with existing chunks should be skipped."""

    context = setup_ingestion

    existing_document = SimpleNamespace(
        id=1,
        checksum=context["document"].checksum,
    )

    context["monkeypatch"].setattr(
        KnowledgeRepository,
        "get_document_by_source_path",
        lambda self, source_path: existing_document,
    )

    context["monkeypatch"].setattr(
        KnowledgeRepository,
        "has_chunks",
        lambda self, document_id: True,
    )

    context["monkeypatch"].setattr(
        KnowledgeRepository,
        "has_embeddings",
        lambda self, document_id: True,
    )

    result = ingestion.ingest_knowledge_base(
        db=context["db"],
        knowledge_base_path=context["knowledge_base"],
    )

    assert result.unchanged == 1
    assert result.created == 0
    assert result.updated == 0
    assert result.failed == 0
    assert len(context["saved_documents"]) == 0


def test_ingestion_repairs_document_without_chunks(setup_ingestion):
    """Unchanged articles without chunks should be processed again."""

    context = setup_ingestion

    existing_document = SimpleNamespace(
        id=1,
        checksum=context["document"].checksum,
    )

    context["monkeypatch"].setattr(
        KnowledgeRepository,
        "get_document_by_source_path",
        lambda self, source_path: existing_document,
    )

    context["monkeypatch"].setattr(
        KnowledgeRepository,
        "has_chunks",
        lambda self, document_id: False,
    )

    result = ingestion.ingest_knowledge_base(
        db=context["db"],
        knowledge_base_path=context["knowledge_base"],
    )

    assert result.updated == 1
    assert result.created == 0
    assert result.unchanged == 0
    assert result.failed == 0
    assert len(context["saved_documents"]) == 1
