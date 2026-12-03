
from collections.abc import Sequence
from typing import Protocol

import httpx
from openai import OpenAI

from app.core.config import settings


class EmbeddingError(Exception):
    """Raised when embedding generation or validation fails."""


class EmbeddingProvider(Protocol):
    """Common interface for embedding providers."""

    def embed_batch(
        self,
        texts: Sequence[str],
        dimensions: int,
    ) -> list[list[float]]:
        """Generate embeddings for a batch of texts."""
        ...


class OpenAIEmbeddingProvider:
    """Embedding provider implementation using OpenAI."""

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout: float = 30.0,
        max_retries: int = 2,
    ) -> None:
        if not api_key:
            raise EmbeddingError("OPENAI_API_KEY is not configured")

        self.model = model
        self.client = OpenAI(
            api_key=api_key,
            timeout=timeout,
            max_retries=max_retries,
        )

    def embed_batch(
        self,
        texts: Sequence[str],
        dimensions: int,
    ) -> list[list[float]]:
        if not texts:
            return []

        try:
            response = self.client.embeddings.create(
                model=self.model,
                input=list(texts),
                dimensions=dimensions,
            )

            ordered_data = sorted(
                response.data,
                key=lambda item: item.index,
            )

            return [item.embedding for item in ordered_data]

        except Exception as exc:
            raise EmbeddingError(
                f"OpenAI embedding request failed: {exc}"
            ) from exc


class OllamaEmbeddingProvider:
    """Embedding provider implementation using local Ollama."""

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout: float = 60.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def embed_batch(
        self,
        texts: Sequence[str],
        dimensions: int,
    ) -> list[list[float]]:
        if not texts:
            return []

        try:
            response = httpx.post(
                f"{self.base_url}/api/embed",
                json={
                    "model": self.model,
                    "input": list(texts),
                },
                timeout=self.timeout,
            )

            response.raise_for_status()

            data = response.json()
            embeddings = data.get("embeddings")

            if not isinstance(embeddings, list):
                raise EmbeddingError(
                    "Ollama returned an invalid embedding response"
                )

            return embeddings

        except EmbeddingError:
            raise

        except Exception as exc:
            raise EmbeddingError(
                f"Ollama embedding request failed: {exc}"
            ) from exc


class EmbeddingService:
    """Provider-independent service for generating text embeddings."""

    def __init__(
        self,
        provider: EmbeddingProvider,
        dimensions: int = 768,
        batch_size: int = 100,
    ) -> None:
        if dimensions <= 0:
            raise ValueError("Embedding dimensions must be positive")

        if batch_size <= 0:
            raise ValueError("Batch size must be positive")

        self.provider = provider
        self.dimensions = dimensions
        self.batch_size = batch_size

    def embed_texts(
        self,
        texts: Sequence[str],
    ) -> list[list[float]]:
        if not texts:
            return []

        normalized_texts = []

        for text in texts:
            if not isinstance(text, str) or not text.strip():
                raise ValueError("Embedding input cannot be empty")

            normalized_texts.append(text.strip())

        all_embeddings: list[list[float]] = []

        for start in range(0, len(normalized_texts), self.batch_size):
            batch = normalized_texts[
                start : start + self.batch_size
            ]

            embeddings = self.provider.embed_batch(
                texts=batch,
                dimensions=self.dimensions,
            )

            if len(embeddings) != len(batch):
                raise EmbeddingError(
                    "Embedding provider returned an incorrect "
                    "number of vectors"
                )

            for embedding in embeddings:
                if len(embedding) != self.dimensions:
                    raise EmbeddingError(
                        f"Expected {self.dimensions} dimensions, "
                        f"received {len(embedding)}"
                    )

                all_embeddings.append(embedding)

        return all_embeddings


def create_embedding_service() -> EmbeddingService:
    """Create the configured embedding service."""

    provider_name = settings.EMBEDDING_PROVIDER.lower()

    if provider_name == "openai":
        provider = OpenAIEmbeddingProvider(
            api_key=settings.OPENAI_API_KEY or "",
            model=settings.EMBEDDING_MODEL,
        )

    elif provider_name == "ollama":
        provider = OllamaEmbeddingProvider(
            base_url=settings.OLLAMA_BASE_URL,
            model=settings.EMBEDDING_MODEL,
        )

    else:
        raise ValueError(
            f"Unsupported embedding provider: {provider_name}"
        )

    return EmbeddingService(
        provider=provider,
        dimensions=settings.EMBEDDING_DIMENSIONS,
    )
