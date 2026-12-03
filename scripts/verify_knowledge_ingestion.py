
from pathlib import Path

from app.core.config import settings
from app.infrastructure.database.session import SessionLocal
from app.modules.knowledge.embeddings import EmbeddingService
from app.modules.knowledge.ingestion import ingest_knowledge_base


class MockEmbeddingProvider:
    """Generate fake embeddings without calling OpenAI."""

    def embed_batch(self, texts, dimensions):
        return [
            [0.1] * dimensions
            for _ in texts
        ]


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    knowledge_base_path = project_root / "data" / "knowledge_base"

    embedding_service = EmbeddingService(
        provider=MockEmbeddingProvider(),
        dimensions=settings.EMBEDDING_DIMENSIONS,
    )

    db = SessionLocal()

    try:
        result = ingest_knowledge_base(
            db=db,
            knowledge_base_path=knowledge_base_path,
            embedding_service=embedding_service,
        )

        print("\nMock Knowledge Base Ingestion Result")
        print("=" * 45)
        print(result.model_dump_json(indent=2))

        if result.failed:
            raise RuntimeError("Knowledge base ingestion reported failures")

    finally:
        db.close()


if __name__ == "__main__":
    main()
