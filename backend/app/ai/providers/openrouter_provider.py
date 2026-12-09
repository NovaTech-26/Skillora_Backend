import httpx
from typing import Optional, Dict, Any
from .base import BaseProvider
from ..exceptions import (
    AuthenticationError,
    RateLimitError,
    TimeoutError,
    NetworkError,
    MalformedResponseError,
    ProviderError
)

class OpenRouterProvider(BaseProvider):
    """OpenRouter Cloud AI Provider Implementation via httpx."""

    def __init__(self, api_key: str, model: str = "anthropic/claude-3.5-sonnet"):
        if not api_key:
            raise AuthenticationError("OpenRouter API key is missing or empty.")
        self.api_key = api_key
        self.model = model
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"

    def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        response_format: Optional[Dict[str, Any]] = None
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://skillora.ai",
            "X-Title": "Skillora AI",
            "Content-Type": "application/json"
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.post(self.base_url, json=payload, headers=headers)

                if response.status_code == 401 or response.status_code == 403:
                    raise AuthenticationError(f"OpenRouter Authentication failed (status {response.status_code}): {response.text}")
                if response.status_code == 429:
                    raise RateLimitError("OpenRouter Rate limit exceeded.")
                if response.status_code >= 400:
                    raise ProviderError(f"OpenRouter API error (status {response.status_code}): {response.text}")

                data = response.json()
                if not data or "choices" not in data or not data["choices"]:
                    raise MalformedResponseError("OpenRouter returned malformed response.")

                content = data["choices"][0]["message"]["content"]
                if content is None:
                    raise MalformedResponseError("OpenRouter returned null content.")
                return content.strip()

        except httpx.TimeoutException as e:
            raise TimeoutError(f"OpenRouter request timed out: {e}") from e
        except httpx.NetworkError as e:
            raise NetworkError(f"OpenRouter network error: {e}") from e
        except (AuthenticationError, RateLimitError, ProviderError, MalformedResponseError, TimeoutError, NetworkError):
            raise
        except Exception as e:
            raise ProviderError(f"OpenRouter unexpected error: {e}") from e
