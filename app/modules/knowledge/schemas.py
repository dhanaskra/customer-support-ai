
from pydantic import BaseModel, ConfigDict, Field, field_validator


class KnowledgeDocumentInput(BaseModel):
    """Validated content extracted from a Markdown article."""

    model_config = ConfigDict(str_strip_whitespace=True)

    article_id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=100)
    content: str = Field(min_length=1)
    source_path: str = Field(min_length=1, max_length=500)
    checksum: str = Field(min_length=64, max_length=64)
    metadata: dict = Field(default_factory=dict)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Article content cannot be empty")
        return value.strip()

    @field_validator("checksum")
    @classmethod
    def validate_checksum(cls, value: str) -> str:
        if len(value) != 64:
            raise ValueError("Checksum must be a SHA-256 hexadecimal digest")

        try:
            int(value, 16)
        except ValueError as exc:
            raise ValueError("Checksum must contain hexadecimal characters") from exc

        return value.lower()


class IngestionResult(BaseModel):
    """Summary of a knowledge ingestion operation."""

    discovered: int = 0
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    failed: int = 0
    errors: list[str] = Field(default_factory=list)


class KnowledgeSearchRequest(BaseModel):
    """Input for searching the knowledge base."""

    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=5, ge=1, le=20)
    category: str | None = Field(default=None, max_length=100)


class KnowledgeSearchResult(BaseModel):
    """A relevant knowledge chunk returned by semantic search."""

    article_id: str
    title: str
    category: str
    section_title: str | None
    content: str
    distance: float
