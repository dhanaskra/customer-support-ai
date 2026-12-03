
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.infrastructure.database.models import (
    KnowledgeChunk,
    KnowledgeDocument,
)
from app.modules.knowledge.pipeline import EmbeddedChunk
from app.modules.knowledge.schemas import (
    KnowledgeDocumentInput,
    KnowledgeSearchResult,
)


class KnowledgeRepository:
    """Database operations for knowledge documents and chunks."""

    def __init__(self, db: Session):
        self.db = db
    
    def get_document_by_source_path(
        self,
        source_path: str,
    ) -> KnowledgeDocument | None:
        """Find a knowledge document using its source file path."""

        return self.db.scalar(
            select(KnowledgeDocument).where(
                KnowledgeDocument.source_path == source_path
            )
        )

    def has_chunks(self, document_id: int) -> bool:
        """Check whether a document has at least one stored chunk."""

        chunk_id = self.db.scalar(
            select(KnowledgeChunk.id)
            .where(KnowledgeChunk.document_id == document_id)
            .limit(1)
        )

        return chunk_id is not None
    
    def has_embeddings(self, document_id: int) -> bool:
        """Check whether a document has generated embeddings."""

        embedding_id = self.db.scalar(
            select(KnowledgeChunk.id)
            .where(
            KnowledgeChunk.document_id == document_id,
            KnowledgeChunk.embedding.is_not(None),
        )
        .limit(1)
        )

        return embedding_id is not None
    
    def search_similar_chunks(
        self,
        query_embedding: list[float],
        limit: int = 5,
        category: str | None = None,
    ) -> list[KnowledgeSearchResult]:
        """Find the most relevant knowledge chunks using cosine distance."""

        if not query_embedding:
            raise ValueError("Query embedding cannot be empty")

        if limit < 1:
            raise ValueError("Search limit must be at least 1")

        distance = KnowledgeChunk.embedding.cosine_distance(
            query_embedding
        )

        statement = (
            select(
                KnowledgeDocument.article_id,
                KnowledgeDocument.title,
                KnowledgeDocument.category,
                KnowledgeChunk.section_title,
                KnowledgeChunk.content,
                distance.label("distance"),
            )
            .join(
                KnowledgeChunk,
                KnowledgeChunk.document_id == KnowledgeDocument.id,
            )
            .where(
                KnowledgeDocument.is_active.is_(True),
                KnowledgeChunk.embedding.is_not(None),
            )
        )

        if category:
            statement = statement.where(
                KnowledgeDocument.category == category
            )

        rows = self.db.execute(
            statement.order_by(distance).limit(limit)
        ).all()

        return [
            KnowledgeSearchResult(
                article_id=row.article_id,
                title=row.title,
                category=row.category,
                section_title=row.section_title,
                content=row.content,
                distance=float(row.distance),
            )
            for row in rows
        ]

    def save_document_chunks(
        self,
        document: KnowledgeDocumentInput,
        chunks: list[EmbeddedChunk],
    ) -> int:
        """Create or update a document and replace its chunks atomically."""

        try:
            existing = self.db.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.source_path == document.source_path
                )
            )

            if existing is None:
                existing = self.db.scalar(
                    select(KnowledgeDocument).where(
                        KnowledgeDocument.article_id == document.article_id
                    )
                )

            if existing is None:
                existing = KnowledgeDocument(
                    article_id=document.article_id,
                    title=document.title,
                    category=document.category,
                    source_path=document.source_path,
                    checksum=document.checksum,
                    document_metadata=document.metadata,
                    is_active=True,
                )
                self.db.add(existing)
                self.db.flush()
            else:
                existing.article_id = document.article_id
                existing.title = document.title
                existing.category = document.category
                existing.source_path = document.source_path
                existing.checksum = document.checksum
                existing.document_metadata = document.metadata
                existing.is_active = True

                self.db.flush()

            self.db.execute(
                delete(KnowledgeChunk).where(
                    KnowledgeChunk.document_id == existing.id
                )
            )

            new_chunks = [
                KnowledgeChunk(
                    document_id=existing.id,
                    section_title=chunk.section_title,
                    content=chunk.content,
                    chunk_index=chunk.chunk_index,
                    embedding=chunk.embedding,
                )
                for chunk in chunks
            ]

            self.db.add_all(new_chunks)
            self.db.commit()

            return len(new_chunks)

        except Exception:
            self.db.rollback()
            raise

    def get_document_by_article_id(
        self,
        article_id: str,
    ) -> KnowledgeDocument | None:
        """Retrieve a document using its article ID."""

        return self.db.scalar(
            select(KnowledgeDocument).where(
                KnowledgeDocument.article_id == article_id
            )
        )
