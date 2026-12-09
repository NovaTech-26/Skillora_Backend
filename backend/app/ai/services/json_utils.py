"""Shared JSON extraction and safe field normalization helpers for AI services."""

import json
import re
from typing import Any, Optional

from ..exceptions import MalformedResponseError

_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2}|21\d{2})\b")


def parse_json_object(raw_response: Any, context_label: str) -> dict[str, Any]:
    """Parse a JSON object from an LLM text response.

    Supports raw JSON, markdown code fences, and JSON objects surrounded by
    brief explanatory text while still raising ``MalformedResponseError`` when
    the payload is empty, truncated, invalid JSON, or not a JSON object.
    """
    if not isinstance(raw_response, str) or not raw_response.strip():
        raise MalformedResponseError(f"Failed to parse {context_label} JSON: empty response.")

    cleaned = raw_response.strip()
    candidates: list[str] = []

    if cleaned.startswith("```"):
        unfenced = cleaned
        if unfenced.lower().startswith("```json"):
            unfenced = unfenced[7:]
        else:
            unfenced = unfenced[3:]
        if unfenced.endswith("```"):
            unfenced = unfenced[:-3]
        candidates.append(unfenced.strip())

    fence_match = _FENCED_JSON_RE.search(cleaned)
    if fence_match:
        candidates.append(fence_match.group(1).strip())

    candidates.append(cleaned)

    last_error: Optional[Exception] = None
    for candidate in candidates:
        if not candidate:
            continue
        try:
            data = json.loads(candidate)
            break
        except json.JSONDecodeError as exc:
            last_error = exc
            # Fallback: extract a single complete JSON object if wrapped in prose
            brace_idx = candidate.find("{")
            if brace_idx != -1:
                try:
                    obj, end_idx = json.JSONDecoder().raw_decode(candidate, brace_idx)
                    trailing = candidate[end_idx:].strip()
                    if not trailing or not trailing.startswith(("]", "}", "{", "[", ",", ":")):
                        data = obj
                        break
                except json.JSONDecodeError as raw_exc:
                    last_error = raw_exc
    else:
        raise MalformedResponseError(f"Failed to parse {context_label} JSON: {last_error}")

    if not isinstance(data, dict):
        raise MalformedResponseError(f"{context_label.capitalize()} response must be a JSON object.")

    return data


def ensure_list_fields(data: dict[str, Any], keys: tuple[str, ...]) -> None:
    """Replace explicit JSON null values on list fields with empty lists."""
    for key in keys:
        if key in data and data[key] is None:
            data[key] = []


def coerce_optional_year(value: Any) -> Optional[int]:
    """Coerce a graduation year value (int or string like 'May 2025') to int or None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            return int(stripped)
        except ValueError:
            matches = _YEAR_RE.findall(stripped)
            if matches:
                return int(matches[-1])
            return None
    return None


def coerce_str_list(value: Any) -> list[str]:
    """Normalize a list-of-strings field from null, comma-string, or mixed items."""
    if value is None:
        return []
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        if isinstance(item, str):
            s = item.strip()
            if s:
                result.append(s)
        elif isinstance(item, dict):
            text = item.get("name") or item.get("skill_name") or item.get("text") or item.get("description")
            if isinstance(text, str) and text.strip():
                result.append(text.strip())
    return result
