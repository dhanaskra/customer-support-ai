
from pydantic import BaseModel, Field


class KnowledgeAnswerRequest(BaseModel):
    """Customer question submitted for a knowledge-based answer."""

    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=5, ge=1, le=20)
    category: str | None = Field(default=None, max_length=100)


class KnowledgeCitation(BaseModel):
    """Source article section used to generate an answer."""

    article_id: str
    title: str
    category: str
    section_title: str | None


class KnowledgeAnswerResponse(BaseModel):
    """Generated answer with its knowledge-base sources."""

    answer: str
    citations: list[KnowledgeCitation] = Field(default_factory=list)
