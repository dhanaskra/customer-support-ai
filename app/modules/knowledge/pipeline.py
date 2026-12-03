
from dataclasses import dataclass

from app.modules.knowledge.chunking import (
    ChunkingConfig,
    chunk_markdown,
)
from app.modules.knowledge.embeddings import EmbeddingService


@dataclass
class EmbeddedChunk:
    """A semantic chunk with its final embedding."""

    section_title: str
    content: str
    chunk_index: int
    token_count: int
    embedding: list[float]


def create_embedded_chunks(
    content: str,
    embedding_service: EmbeddingService,
    config: ChunkingConfig | None = None,
) -> list[EmbeddedChunk]:
    """
    Split Markdown into semantic chunks and generate
    final embeddings for knowledge retrieval.
    """

    if not content.strip():
        return []

    # Stage 1: Semantic chunking.
    # Paragraph embeddings are used to identify topic boundaries.
    semantic_chunks = chunk_markdown(
        content=content,
        embed_texts=embedding_service.embed_texts,
        config=config,
    )

    if not semantic_chunks:
        return []

    # Stage 2: Generate final embeddings.
    # These vectors will be stored in PostgreSQL + pgvector.
    final_embeddings = embedding_service.embed_texts(
        [chunk.content for chunk in semantic_chunks]
    )

    if len(final_embeddings) != len(semantic_chunks):
        raise ValueError(
            "Final embedding count does not match semantic chunk count"
        )

    # Stage 3: Combine chunk information and embeddings.
    return [
        EmbeddedChunk(
            section_title=chunk.section_title,
            content=chunk.content,
            chunk_index=chunk.chunk_index,
            token_count=chunk.token_count,
            embedding=embedding,
        )
        for chunk, embedding in zip(
            semantic_chunks,
            final_embeddings,
            strict=True,
        )
    ]
