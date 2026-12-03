
import httpx

from app.core.config import settings


class LLMError(Exception):
    """Raised when the language model request fails."""


class OllamaChatService:
    """Generate responses using a local Ollama chat model."""

    def __init__(self) -> None:
        self.base_url = settings.OLLAMA_BASE_URL.rstrip("/")
        self.model = settings.OLLAMA_CHAT_MODEL
        self.timeout = settings.LLM_TIMEOUT_SECONDS

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Generate a final response without exposing model thinking."""

        payload = {
            "model": self.model,
            "think": False,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                )
                response.raise_for_status()

            result = response.json()
            content = result.get("message", {}).get("content", "").strip()

            if not content:
                raise LLMError("The language model returned an empty response.")

            return content

        except httpx.HTTPError as exc:
            raise LLMError(
                "Unable to communicate with the Ollama language model."
            ) from exc
        except (ValueError, AttributeError, TypeError) as exc:
            raise LLMError(
                "The Ollama language model returned an invalid response."
            ) from exc
