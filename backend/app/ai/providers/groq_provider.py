import json
import logging
from typing import Optional, Dict, Any
from groq import (
    Groq,
    APIError as GroqAPIError,
    APIConnectionError as GroqConnectionError,
    APITimeoutError as GroqTimeoutError,
    RateLimitError as GroqRateLimitError,
    AuthenticationError as GroqAuthError,
)
from .base import BaseProvider
from ..config import GROQ_BASE_URL, GROQ_COMPLETION_TOKEN_MODELS, GROQ_GPT_OSS_MAX_OUTPUT_TOKENS
from ..exceptions import (
    AuthenticationError,
    RateLimitError,
    TimeoutError,
    NetworkError,
    MalformedResponseError,
    ProviderError
)

logger = logging.getLogger(__name__)


def _groq_sdk_base_url(base_url: str) -> str:
    """Return the root URL expected by the ``groq`` SDK.

    The ``groq`` SDK posts to ``/openai/v1/chat/completions`` relative to its
    client ``base_url``. Stripping a trailing ``/openai/v1`` prevents
    double-prefixing ``/openai/v1/openai/v1/chat/completions`` when configured
    with ``https://api.groq.com/openai/v1``.
    """
    normalized = base_url.rstrip("/")
    if normalized.endswith("/openai/v1"):
        return normalized[: -len("/openai/v1")] or "https://api.groq.com"
    return normalized


def _clamp_max_output_tokens(requested: Optional[int]) -> int:
    """Clamp a requested output budget to Groq's documented ceiling.

    Both openai/gpt-oss-20b and openai/gpt-oss-120b support up to 65,536
    output tokens on Groq (131,072-token context window), verified against
    Groq's public model pages. Callers should still size their request from
    the expected payload instead of always asking for the ceiling.
    """
    if requested is None:
        return 2048
    value = int(requested)
    if value <= 0:
        return 1
    return min(value, GROQ_GPT_OSS_MAX_OUTPUT_TOKENS)


class GroqProvider(BaseProvider):
    """Groq Cloud AI Provider Implementation.

    Per-feature model selection lives in ProviderFactory
    (resume = openai/gpt-oss-120b, roadmap = openai/gpt-oss-20b); this
    class only executes a request against https://api.groq.com/openai/v1
    with the model it was constructed with.
    """

    def __init__(self, api_key: str, model: str = "openai/gpt-oss-120b", base_url: Optional[str] = None):
        if not api_key:
            raise AuthenticationError("Groq API key is missing or empty.")
        self.api_key = api_key
        self.model = model
        self.base_url = (base_url or GROQ_BASE_URL).rstrip("/")
        self.client = Groq(
            api_key=self.api_key,
            base_url=_groq_sdk_base_url(self.base_url),
            timeout=60.0,
        )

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

        clamped_max_tokens = _clamp_max_output_tokens(max_tokens)
        kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        # Reasoning models (gpt-oss-20b / gpt-oss-120b) use
        # max_completion_tokens on Groq; reasoning tokens count against it.
        if self.model in GROQ_COMPLETION_TOKEN_MODELS or self.model.startswith("openai/gpt-oss-"):
            kwargs["max_completion_tokens"] = clamped_max_tokens
        else:
            kwargs["max_tokens"] = clamped_max_tokens

        if response_format:
            kwargs["response_format"] = response_format

        expect_json = bool(response_format and response_format.get("type") == "json_object")

        try:
            response = self.client.chat.completions.create(**kwargs)
            if not response or not response.choices:
                raise MalformedResponseError("Groq returned empty or malformed response.")
            choice = response.choices[0]
            finish_reason = getattr(choice, "finish_reason", None)
            finish_str = finish_reason if isinstance(finish_reason, str) else ""
            message = choice.message if choice is not None else None
            content = getattr(message, "content", None) if message is not None else None
            if content is None:
                raise MalformedResponseError(
                    f"Groq returned null content (model={self.model}, finish_reason={finish_str or 'unknown'})."
                )
            stripped = content.strip() if isinstance(content, str) else str(content).strip()

            # Groq signals token-budget exhaustion with finish_reason="length"
            # (the OpenAI-compatible equivalent of MAX_TOKENS). Never hand
            # truncated JSON to callers as if it were a complete answer.
            if finish_str == "length":
                if expect_json:
                    try:
                        json.loads(stripped)
                    except Exception as exc:
                        logger.warning(
                            "Groq JSON output truncated (model=%s, requested_max_tokens=%s): %s",
                            self.model, clamped_max_tokens, exc,
                        )
                        raise MalformedResponseError(
                            f"Groq JSON output was truncated by max_tokens "
                            f"(finish_reason=length, model={self.model}, "
                            f"requested_max_tokens={clamped_max_tokens}): {exc}"
                        ) from exc
                else:
                    logger.warning(
                        "Groq output truncated at %s tokens (model=%s, finish_reason=length)",
                        clamped_max_tokens, self.model,
                    )

            if not stripped:
                raise MalformedResponseError(
                    f"Groq returned empty content (model={self.model}, finish_reason={finish_str or 'unknown'})."
                )
            return stripped

        except MalformedResponseError:
            raise
        except GroqAuthError as e:
            raise AuthenticationError(f"Groq Authentication failed: {e}") from e
        except GroqRateLimitError as e:
            raise RateLimitError(f"Groq Rate limit exceeded: {e}") from e
        except GroqTimeoutError as e:
            raise TimeoutError(f"Groq request timed out: {e}") from e
        except GroqConnectionError as e:
            raise NetworkError(f"Groq network error: {e}") from e
        except GroqAPIError as e:
            status_code = getattr(e, "status_code", None)
            message_text = getattr(e, "message", None) or str(e)
            raise ProviderError(f"Groq API error ({status_code}): {message_text}") from e
        except TimeoutError as e:
            raise TimeoutError(f"Groq request timed out: {e}") from e
        except Exception as e:
            if "timeout" in str(e).lower():
                raise TimeoutError(f"Groq request timed out: {e}") from e
            if "network" in str(e).lower() or "connection" in str(e).lower():
                raise NetworkError(f"Groq network error: {e}") from e
            raise ProviderError(f"Groq unexpected error: {e}") from e
