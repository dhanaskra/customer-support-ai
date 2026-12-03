
from pathlib import Path

from app.infrastructure.database.session import SessionLocal
from app.modules.knowledge.ingestion import ingest_knowledge_base


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    knowledge_base_path = project_root / "data" / "knowledge_base"

    db = SessionLocal()

    try:
        result = ingest_knowledge_base(
            db=db,
            knowledge_base_path=knowledge_base_path,
        )

        print("\nKnowledge Base Ingestion Result")
        print("=" * 40)
        print(result.model_dump_json(indent=2))

    finally:
        db.close()


if __name__ == "__main__":
    main()
