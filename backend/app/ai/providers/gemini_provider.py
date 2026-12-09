import json
import logging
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

logger = logging.getLogger(__name__)

_BLOCKED_FINISH_REASONS = (
    "SAFETY",
    "RECITATION",
    "PROHIBITED_CONTENT",
    "SPII",
    "BLOCKLIST",
    "MALFORMED_FUNCTION_CALL",
    "UNEXPECTED_TOOL_CALL",
    "IMAGE_SAFETY",
)


def _extract_gemini_text(
    response: Any,
    expect_json: bool = False,
) -> str:
    """Extract text from a Gemini response and raise MalformedResponseError with diagnostics."""
    if not response:
        raise MalformedResponseError("Gemini returned empty response.")

    candidates = getattr(response, "candidates", None)
    prompt_feedback = getattr(response, "prompt_feedback", None)
    block_reason = getattr(prompt_feedback, "block_reason", None)

    try:
        raw_text = getattr(response, "text", None)
    except Exception:
        raw_text = None

    if isinstance(candidates, (list, tuple)):
        if len(candidates) == 0:
            if block_reason is not None and str(block_reason):
                raise MalformedResponseError(f"Gemini blocked prompt (block_reason={block_reason}).")
            raise MalformedResponseError("Gemini returned no candidates.")

        candidate = candidates[0]
        finish_reason = getattr(candidate, "finish_reason", None)
        finish_reason_str = str(finish_reason) if finish_reason is not None else ""
        finish_upper = finish_reason_str.upper()

        if any(flag in finish_upper for flag in _BLOCKED_FINISH_REASONS):
            logger.warning("Gemini candidate stopped with finish_reason=%s", finish_reason_str)
            raise MalformedResponseError(f"Gemini response blocked or invalid (finish_reason={finish_reason_str}).")

        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None)
        non_thought_texts: list[str] = []
        has_thoughts = False
        has_function_calls = False

        if isinstance(parts, (list, tuple)):
            for part in parts:
                if getattr(part, "function_call", None) is not None:
                    has_function_calls = True
                part_text = getattr(part, "text", None)
                is_thought = getattr(part, "thought", None) is True
                if is_thought:
                    has_thoughts = True
                    continue
                if isinstance(part_text, str) and part_text:
                    non_thought_texts.append(part_text)

        text = raw_text if isinstance(raw_text, str) and raw_text.strip() else "".join(non_thought_texts)

        if not text or not text.strip():
            logger.warning(
                "Gemini returned empty text (finish_reason=%s, has_thoughts=%s, has_function_calls=%s)",
                finish_reason_str or "unknown",
                has_thoughts,
                has_function_calls,
            )
            if "MAX_TOKENS" in finish_upper:
                raise MalformedResponseError(
                    "Gemini exhausted max_output_tokens before producing output text (finish_reason=MAX_TOKENS)."
                )
            if has_function_calls:
                raise MalformedResponseError(
                    "Gemini returned function_call parts instead of text output."
                )
            raise MalformedResponseError(
                f"Gemini returned empty response text (finish_reason={finish_reason_str or 'unknown'})."
            )

        stripped = text.strip()
        if expect_json and "MAX_TOKENS" in finish_upper:
            try:
                json.loads(stripped)
            except Exception as exc:
                logger.warning("Gemini JSON output truncated at MAX_TOKENS: %s", exc)
                raise MalformedResponseError(
                    f"Gemini JSON output was truncated (finish_reason={finish_reason_str})."
                ) from exc

        return stripped

    if not isinstance(raw_text, str) or not raw_text.strip():
        raise MalformedResponseError("Gemini returned empty or malformed response.")
    return raw_text.strip()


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
        expect_json = bool(response_format and response_format.get("type") == "json_object")
        config_kwargs = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if system_prompt:
            config_kwargs["system_instruction"] = system_prompt

        if expect_json:
            config_kwargs["response_mime_type"] = "application/json"

        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=genai.types.GenerateContentConfig(**config_kwargs)
            )

            return _extract_gemini_text(response, expect_json=expect_json)

        except (
            AuthenticationError,
            RateLimitError,
            TimeoutError,
            NetworkError,
            MalformedResponseError,
            ProviderError,
        ):
            raise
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
