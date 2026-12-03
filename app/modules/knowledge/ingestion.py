
import hashlib
import json
from pathlib import Path

import frontmatter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.models import KnowledgeDocument
from app.modules.knowledge.embeddings import (
    EmbeddingService,
    create_embedding_service,
)
from app.modules.knowledge.pipeline import create_embedded_chunks
from app.modules.knowledge.repository import KnowledgeRepository
from app.modules.knowledge.schemas import (
    IngestionResult,
    KnowledgeDocumentInput,
)


def calculate_checksum(content: bytes) -> str:
    """Calculate the SHA-256 checksum of a file."""
    return hashlib.sha256(content).hexdigest()


def load_markdown_document(
    file_path: Path,
    knowledge_base_path: Path,
) -> KnowledgeDocumentInput:
    """Read and validate a Markdown knowledge article."""

    raw_content = file_path.read_bytes()
    parsed_document = frontmatter.loads(raw_content.decode("utf-8"))
    metadata = parsed_document.metadata

    article_id = metadata.get("article_id")
    title = metadata.get("title")
    category = metadata.get("category")

    if not article_id:
        raise ValueError("Missing required metadata: article_id")

    if not title:
        raise ValueError("Missing required metadata: title")

    if not category:
        raise ValueError("Missing required metadata: category")

    additional_metadata = {
        key: value
        for key, value in metadata.items()
        if key not in {"article_id", "title", "category"}
    }

    additional_metadata = json.loads(
        json.dumps(additional_metadata, default=str)
    )

    relative_path = file_path.relative_to(knowledge_base_path).as_posix()

    return KnowledgeDocumentInput(
        article_id=str(article_id),
        title=str(title),
        category=str(category),
        content=parsed_document.content,
        source_path=relative_path,
        checksum=calculate_checksum(raw_content),
        metadata=additional_metadata,
    )


def ingest_knowledge_base(
    db: Session,
    knowledge_base_path: str | Path,
    embedding_service: EmbeddingService | None = None,
) -> IngestionResult:
    """Ingest Markdown articles, generate embeddings, and save chunks."""

    root_path = Path(knowledge_base_path).resolve()

    if not root_path.exists() or not root_path.is_dir():
        raise FileNotFoundError(
            f"Knowledge base directory not found: {root_path}"
        )

    markdown_files = sorted(root_path.rglob("*.md"))

    result = IngestionResult(discovered=len(markdown_files))
    repository = KnowledgeRepository(db)
    service = embedding_service

    for file_path in markdown_files:
        try:
            document = load_markdown_document(file_path, root_path)

            existing_document = repository.get_document_by_source_path(
                document.source_path
            )

            article_owner = db.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.article_id == document.article_id
                )
            )

            if (
                article_owner is not None
                and (
                    existing_document is None
                    or article_owner.id != existing_document.id
                )
            ):
                raise ValueError(
                    "Article ID already exists in another source file"
                )

            is_new_document = existing_document is None

            if existing_document is not None:
                has_chunks = repository.has_chunks(existing_document.id)

                has_embeddings = repository.has_embeddings(existing_document.id)

                if (
                    existing_document.checksum == document.checksum
                    and has_chunks
                    and has_embeddings
                ):
                    result.unchanged += 1
                    continue

            if service is None:
                service = create_embedding_service()

            chunks = create_embedded_chunks(
                content=document.content,
                embedding_service=service,
            )

            if not chunks:
                raise ValueError("No chunks were generated for this article")

            repository.save_document_chunks(
                document=document,
                chunks=chunks,
            )

            if is_new_document:
                result.created += 1
            else:
                result.updated += 1

        except Exception as exc:
            db.rollback()
            result.failed += 1
            result.errors.append(f"{file_path.name}: {exc}")

    return result
