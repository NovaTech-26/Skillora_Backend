import time
from typing import Optional, Dict, Any
from groq import Groq, APIError as GroqAPIError, RateLimitError as GroqRateLimitError, AuthenticationError as GroqAuthError
from .base import BaseProvider
from ..exceptions import (
    AuthenticationError,
    RateLimitError,
    TimeoutError,
    NetworkError,
    MalformedResponseError,
    ProviderError
)

class GroqProvider(BaseProvider):
    """Groq Cloud AI Provider Implementation (Default Primary)."""

    def __init__(self, api_key: str, model: str = "llama-3.3-70b-versatile"):
        if not api_key:
            raise AuthenticationError("Groq API key is missing or empty.")
        self.api_key = api_key
        self.model = model
        self.client = Groq(api_key=self.api_key, timeout=30.0)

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

        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }

        if response_format:
            kwargs["response_format"] = response_format

        try:
            response = self.client.chat.completions.create(**kwargs)
            if not response or not response.choices:
                raise MalformedResponseError("Groq returned empty or malformed response.")
            content = response.choices[0].message.content
            if content is None:
                raise MalformedResponseError("Groq returned null content.")
            return content.strip()

        except GroqAuthError as e:
            raise AuthenticationError(f"Groq Authentication failed: {e}") from e
        except GroqRateLimitError as e:
            raise RateLimitError(f"Groq Rate limit exceeded: {e}") from e
        except GroqAPIError as e:
            raise ProviderError(f"Groq API error ({e.status_code}): {e.message}") from e
        except TimeoutError as e:
            raise TimeoutError(f"Groq request timed out: {e}") from e
        except Exception as e:
            if "timeout" in str(e).lower():
                raise TimeoutError(f"Groq request timed out: {e}") from e
            if "network" in str(e).lower() or "connection" in str(e).lower():
                raise NetworkError(f"Groq network error: {e}") from e
            raise ProviderError(f"Groq unexpected error: {e}") from e
