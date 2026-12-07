import json
import re
from typing import Optional
from ..providers.factory import ProviderFactory
from ..schemas.ai_schemas import JobAnalysisResponse
from ..exceptions import MalformedResponseError


# Helper: normalize whitespace for comparison
_WS_PATTERN = re.compile(r'\s+')


def _normalize_ws(text: str) -> str:
    """Normalize whitespace: collapse runs of whitespace to single space, strip."""
    return _WS_PATTERN.sub(' ', text).strip()


def analyze_job_description(
    job_description_text: str,
    provider_override: Optional[str] = None
) -> JobAnalysisResponse:
    """
    Analyzes a job description and extracts structured information using a configured Cloud AI provider.

    Args:
        job_description_text: Plain text extracted from job description.
        provider_override: Optional AI provider name (groq, gemini, openrouter).

    Returns:
        JobAnalysisResponse: Structured job analysis information.

    Raises:
        ValueError: If job_description_text is empty or whitespace-only.
        MalformedResponseError: If AI response cannot be parsed as JSON.
        ... and other provider-specific exceptions.
    """
    if not job_description_text or not job_description_text.strip():
        raise ValueError("Job description text cannot be empty.")

    provider = ProviderFactory.get_provider(provider_override)

    system_prompt = (
        "You are Skillora, an expert Job Description Analyzer. "
        "Extract detailed information from the job description and return valid JSON "
        "matching the requested JobAnalysisResponse structure. "
        "Clearly distinguish REQUIRED skills/qualifications from PREFERRED ones. "
        "Include evidence from the text for all extracted items. Do not invent information. "
        "Return raw JSON without markdown code fences."
    )

    prompt = f"""
Extract the following information from the job description and return ONLY valid JSON matching this exact structure:
{{
  "job_title": "Exact job title",
  "required_technical_skills": [{{"skill_name": "Python", "evidence": "exact verbatim substring from job description", "is_required": true, "category": "technical"}}],
  "preferred_technical_skills": [{{"skill_name": "Redis", "evidence": "exact verbatim substring from job description", "is_required": false, "category": "technical"}}],
  "soft_skills": [{{"skill_name": "Communication", "evidence": "exact verbatim substring from job description", "is_required": true, "category": "soft"}}],
  "education_requirements": [{{"degree": "Bachelor's in Computer Science", "is_required": true, "field_of_study": "Computer Science", "evidence": "exact verbatim substring"}}],
  "experience_requirements": [{{"years_required": 2, "years_preferred": null, "is_required": true, "description": "...", "evidence": "exact verbatim substring"}}],
  "responsibilities": [{{"description": "...", "evidence": "exact verbatim substring", "category": "core"}}],
  "tools_technologies": [{{"skill_name": "Docker", "evidence": "exact verbatim substring", "is_required": true, "category": "tool"}}],
  "important_qualifications": [{{"name": "...", "is_required": true, "evidence": "exact verbatim substring"}}],
  "missing_information": []
}}

CRITICAL RULES:
- Every non-null "evidence" string MUST be an exact verbatim substring copied directly from the JOB DESCRIPTION TEXT below (do NOT paraphrase or alter characters in "evidence"). If unsure, set "evidence" to null.
- Use "skill_name" for all skill/tool items.
- Never invent requirements not present in the text.

JOB DESCRIPTION TEXT:
{job_description_text}
"""

    raw_response = provider.generate_text(
        prompt=prompt,
        system_prompt=system_prompt,
        temperature=0.1,
        response_format={"type": "json_object"}
    )

    # Validate provider response before processing
    if raw_response is None or raw_response == "" or not isinstance(raw_response, str):
        raise MalformedResponseError(
            "Provider returned an invalid response (None, empty, or non-string). "
            "Check provider configuration and API keys."
        )

    try:
        cleaned = raw_response.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        data = json.loads(cleaned.strip())
    except Exception as e:
        raise MalformedResponseError(f"Failed to parse job analysis JSON: {e}")

    if not isinstance(data, dict):
        raise MalformedResponseError("Job analysis response must be a JSON object.")

    for list_key, default_required, default_cat in (
        ("required_technical_skills", True, "technical"),
        ("preferred_technical_skills", False, "technical"),
        ("soft_skills", True, "soft"),
        ("tools_technologies", True, "tool"),
    ):
        items = data.get(list_key)
        if isinstance(items, list):
            normalized = []
            for item in items:
                if isinstance(item, dict):
                    item = dict(item)
                    if "skill_name" not in item:
                        item["skill_name"] = item.pop("skill", None) or item.pop("name", None) or ""
                    item.setdefault("is_required", default_required)
                    item.setdefault("category", default_cat)
                    if item.get("skill_name"):
                        normalized.append(item)
            data[list_key] = normalized

    # Validate that evidence strings appear in the original job description text
    _validate_evidence(job_description_text, data)

    try:
        return JobAnalysisResponse(**data)
    except Exception as e:
        raise MalformedResponseError(f"Job analysis schema validation failed: {e}") from e


def _validate_evidence(job_description_text: str, data: dict) -> None:
    """
    Validate that all non-empty evidence strings from the AI response
    actually occur in the original job description text (allowing for
    reasonable whitespace differences).

    Raises:
        MalformedResponseError: If fabricated evidence is detected.
    """
    # Normalize the job description once
    norm_desc = _normalize_ws(job_description_text)

    # Collect all evidence strings from the data structure
    evidence_locations: list[tuple[str, str]] = []  # (field_name, evidence_text)

    def _collect_evidence(obj, prefix: str = "") -> None:
        """Recursively collect evidence strings from the data dict."""
        if not isinstance(obj, dict):
            return
        for key, value in obj.items():
            full_key = f"{prefix}.{key}" if prefix else key
            if key == "evidence" and isinstance(value, str) and value.strip():
                evidence_locations.append((full_key, value))
            elif isinstance(value, dict):
                _collect_evidence(value, full_key)
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    if isinstance(item, dict):
                        _collect_evidence(item, f"{full_key}[{i}]")

    _collect_evidence(data)

    # Validate each piece of evidence
    for field_name, evidence in evidence_locations:
        norm_evidence = _normalize_ws(evidence)
        if not norm_evidence:
            continue  # Skip empty evidence after stripping
        # Check if the normalized evidence appears in the normalized job description
        if norm_evidence not in norm_desc:
            raise MalformedResponseError(
                f"Fabricated evidence detected in {field_name}: '{evidence[:80]}...' "
                f"does not appear in the original job description. "
                f"Evidence must be traceable to the input text."
            )