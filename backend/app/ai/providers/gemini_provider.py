from typing import Optional, Dict, Any
from google import genai
from google.genai.errors import APIError as GeminiAPIError
from .base import BaseProvider
from ..exceptions import (
    AuthenticationError,
    RateLimitError,
    TimeoutError,
    NetworkError,
    MalformedResponseError,
    ProviderError
)

class GeminiProvider(BaseProvider):
    """Google Gemini Cloud AI Provider Implementation using google-genai."""

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash"):
        if not api_key:
            raise AuthenticationError("Gemini API key is missing or empty.")
        self.api_key = api_key
        self.model = model
        # Initialize the official google-genai client
        self.client = genai.Client(api_key=self.api_key)

    def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        response_format: Optional[Dict[str, Any]] = None
    ) -> str:
        config_kwargs = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if system_prompt:
            config_kwargs["system_instruction"] = system_prompt

        if response_format and response_format.get("type") == "json_object":
            config_kwargs["response_mime_type"] = "application/json"

        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=genai.types.GenerateContentConfig(**config_kwargs)
            )

            if not response or not response.text:
                raise MalformedResponseError("Gemini returned empty or malformed response.")
            return response.text.strip()

        except GeminiAPIError as e:
            err_str = str(e).lower()
            if "api key" in err_str or "unauthenticated" in err_str or "403" in err_str:
                raise AuthenticationError(f"Gemini Authentication failed: {e}") from e
            if "rate limit" in err_str or "429" in err_str:
                raise RateLimitError(f"Gemini Rate limit exceeded: {e}") from e
            if "timeout" in err_str:
                raise TimeoutError(f"Gemini request timed out: {e}") from e
            raise ProviderError(f"Gemini API error: {e}") from e
        except TimeoutError as e:
            raise TimeoutError(f"Gemini request timed out: {e}") from e
        except Exception as e:
            err_str = str(e).lower()
            if "auth" in err_str or "key" in err_str:
                raise AuthenticationError(f"Gemini Authentication failed: {e}") from e
            if "rate limit" in err_str or "429" in err_str:
                raise RateLimitError(f"Gemini Rate limit exceeded: {e}") from e
            if "timeout" in err_str:
                raise TimeoutError(f"Gemini request timed out: {e}") from e
            if "network" in err_str or "connection" in err_str:
                raise NetworkError(f"Gemini network error: {e}") from e
            raise ProviderError(f"Gemini unexpected error: {e}") from e
