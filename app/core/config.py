
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Central application configuration.

    Values are loaded from environment variables
    and the local .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "Customer Support AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/customer_support"
    )

   
    # LLM
    LLM_PROVIDER: str = "ollama"
    OPENAI_API_KEY: str | None = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    OLLAMA_CHAT_MODEL: str = "qwen3.5:2b"
    LLM_TIMEOUT_SECONDS: int = Field(default=60, gt=0)

    # Embeddings
    EMBEDDING_PROVIDER: str = "ollama"
    EMBEDDING_MODEL: str = "nomic-embed-text:latest"
    EMBEDDING_DIMENSIONS: int = Field(default=768, gt=0)
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    # Authentication
    JWT_SECRET_KEY: str = "development-only-change-this-secret"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, gt=0)

    # Refund policy
    AGENT_REFUND_LIMIT: float = Field(default=5000, ge=0)

    # Workflow automation
    N8N_WEBHOOK_URL: str | None = None
    N8N_WEBHOOK_TIMEOUT: int = Field(default=10, gt=0)

    # Logging
    LOG_LEVEL: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """
    Return a cached application settings instance.
    """

    return Settings()


settings = get_settings()
