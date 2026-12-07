import re
import time
import httpx
from typing import Optional, Dict, Any
from .base import BaseProvider
from ..exceptions import (
    AuthenticationError,
    RateLimitError,
    TimeoutError,
    NetworkError,
    MalformedResponseError,
    ProviderError,
)


_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


class NvidiaProvider(BaseProvider):
    """NVIDIA NIM Cloud AI Provider Implementation via httpx (OpenAI-compatible API)."""

    def __init__(self, api_key: str, model: str = "nvidia/nemotron-3-ultra-550b-a55b"):
        if not api_key:
            raise AuthenticationError("NVIDIA API key is missing or empty.")
        self.api_key = api_key
        self.model = model
        self.base_url = "https://integrate.api.nvidia.com/v1/chat/completions"

    def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max(max_tokens, 2048),
        }
        if response_format:
            payload["response_format"] = response_format
        if "nemotron" in self.model.lower():
            payload["chat_template_kwargs"] = {"enable_thinking": False}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        max_attempts = 2
        retryable_statuses = {502, 503, 504}
        timeout_cfg = httpx.Timeout(connect=10.0, read=60.0, write=15.0, pool=10.0)

        for attempt in range(max_attempts):
            try:
                with httpx.Client(timeout=timeout_cfg) as client:
                    response = client.post(self.base_url, json=payload, headers=headers)

                    # Retry without optional parameters if the specific NIM model rejects them
                    if response.status_code == 400 and (
                        "response_format" in payload or "chat_template_kwargs" in payload
                    ):
                        payload.pop("response_format", None)
                        payload.pop("chat_template_kwargs", None)
                        response = client.post(self.base_url, json=payload, headers=headers)

                    if response.status_code in retryable_statuses and attempt + 1 < max_attempts:
                        time.sleep(0.5)
                        continue

                    if response.status_code in (401, 403):
                        raise AuthenticationError(
                            f"NVIDIA Authentication failed (status {response.status_code})."
                        )
                    if response.status_code == 429:
                        raise RateLimitError("NVIDIA Rate limit exceeded.")
                    if response.status_code >= 400:
                        raise ProviderError(
                            f"NVIDIA API error (status {response.status_code}): {response.text}"
                        )

                    data = response.json()
                    if not data or "choices" not in data or not data["choices"]:
                        raise MalformedResponseError("NVIDIA returned malformed response.")

                    content = data["choices"][0].get("message", {}).get("content")
                    if content is None:
                        raise MalformedResponseError("NVIDIA returned null content.")

                    cleaned = _THINK_BLOCK_RE.sub("", content).strip()
                    return cleaned

            except httpx.TimeoutException as e:
                if attempt + 1 < max_attempts:
                    time.sleep(0.5)
                    continue
                raise TimeoutError(f"NVIDIA request timed out: {e}") from e
            except httpx.NetworkError as e:
                if attempt + 1 < max_attempts:
                    time.sleep(0.5)
                    continue
                raise NetworkError(f"NVIDIA network error: {e}") from e
            except (
                AuthenticationError,
                RateLimitError,
                ProviderError,
                MalformedResponseError,
                TimeoutError,
                NetworkError,
            ):
                raise
            except Exception as e:
                raise ProviderError(f"NVIDIA unexpected error: {e}") from e

        raise TimeoutError("NVIDIA request failed after bounded retries.")
