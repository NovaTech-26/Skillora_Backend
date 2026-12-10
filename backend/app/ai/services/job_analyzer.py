import logging
import re
from typing import Any, Optional
from ..providers.factory import ProviderFactory
from ..schemas.ai_schemas import JobAnalysisResponse
from ..exceptions import MalformedResponseError
from .json_utils import coerce_str_list, ensure_list_fields, parse_json_object

logger = logging.getLogger(__name__)

# Helper: normalize whitespace for comparison
_WS_PATTERN = re.compile(r'\s+')
_UNICODE_PUNCT_TRANS = str.maketrans({
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u00a0": " ",
})

_JOB_LIST_FIELDS = (
    "extracted_required_skills",
    "key_responsibilities",
    "required_technical_skills",
    "preferred_technical_skills",
    "soft_skills",
    "education_requirements",
    "experience_requirements",
    "responsibilities",
    "tools_technologies",
    "important_qualifications",
    "missing_information",
)


def _normalize_ws(text: str) -> str:
    """Normalize whitespace: collapse runs of whitespace to single space, strip."""
    return _WS_PATTERN.sub(' ', text).strip()


def _normalize_for_evidence(text: str) -> str:
    """Normalize whitespace, case, and typographic punctuation for evidence tracing."""
    normalized = _normalize_ws(text.translate(_UNICODE_PUNCT_TRANS)).casefold()
    return normalized.strip("\"'`.,;:")


def _coerce_optional_non_negative_years(value: Any) -> Any:
    """Coerce string years like '2+' to int while preserving negative ints for Pydantic ge=0."""
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        match = re.search(r"-?\d+", stripped)
        if match:
            return int(match.group(0))
        return None
    return value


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

    provider = ProviderFactory.get_resume_analysis_provider(provider_override)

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
        max_tokens=8192,
        response_format={"type": "json_object"}
    )

    # Validate provider response before processing
    if raw_response is None or raw_response == "" or not isinstance(raw_response, str):
        raise MalformedResponseError(
            "Provider returned an invalid response (None, empty, or non-string). "
            "Check provider configuration and API keys."
        )

    try:
        data = parse_json_object(raw_response, "job analysis")
    except MalformedResponseError as exc:
        if "must be a JSON object" in str(exc):
            raise MalformedResponseError("Job analysis response must be a JSON object.") from exc
        logger.warning("Job analysis JSON parse failed: %s", exc)
        raise MalformedResponseError(f"Failed to parse job analysis JSON: {exc}") from exc

    ensure_list_fields(data, _JOB_LIST_FIELDS)
    if data.get("experience_level") is None:
        data["experience_level"] = "Not specified"
    for str_list_key in ("extracted_required_skills", "key_responsibilities", "missing_information"):
        if isinstance(data.get(str_list_key), list):
            data[str_list_key] = coerce_str_list(data[str_list_key])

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
                    if "skill_name" not in item or item.get("skill_name") is None:
                        item["skill_name"] = item.pop("skill", None) or item.pop("name", None) or ""
                    if item.get("is_required") is None:
                        item["is_required"] = default_required
                    if not item.get("category"):
                        item["category"] = default_cat
                    if isinstance(item.get("evidence"), list):
                        item["evidence"] = ", ".join(coerce_str_list(item["evidence"])) or None
                    if isinstance(item.get("skill_name"), str) and item["skill_name"].strip():
                        item["skill_name"] = item["skill_name"].strip()
                        normalized.append(item)
                elif isinstance(item, str) and item.strip():
                    normalized.append({
                        "skill_name": item.strip(),
                        "evidence": None,
                        "is_required": default_required,
                        "category": default_cat,
                    })
            data[list_key] = normalized

    if isinstance(data.get("education_requirements"), list):
        norm_edu = []
        for item in data["education_requirements"]:
            if isinstance(item, str) and item.strip():
                norm_edu.append({"degree": item.strip(), "is_required": True})
            elif isinstance(item, dict):
                item = dict(item)
                if not item.get("degree"):
                    if item.get("field_of_study"):
                        item["degree"] = item["field_of_study"]
                    else:
                        continue
                if item.get("is_required") is None:
                    item["is_required"] = True
                norm_edu.append(item)
        data["education_requirements"] = norm_edu

    if isinstance(data.get("experience_requirements"), list):
        norm_exp = []
        for item in data["experience_requirements"]:
            if isinstance(item, str) and item.strip():
                norm_exp.append({"description": item.strip(), "is_required": True})
            elif isinstance(item, dict):
                item = dict(item)
                if item.get("is_required") is None:
                    item["is_required"] = True
                for yr_key in ("years_required", "years_preferred"):
                    if yr_key in item:
                        item[yr_key] = _coerce_optional_non_negative_years(item.get(yr_key))
                norm_exp.append(item)
        data["experience_requirements"] = norm_exp

    if isinstance(data.get("responsibilities"), list):
        norm_resp = []
        for item in data["responsibilities"]:
            if isinstance(item, str) and item.strip():
                norm_resp.append({"description": item.strip(), "evidence": None, "category": "core"})
            elif isinstance(item, dict) and item.get("description"):
                norm_resp.append(item)
        data["responsibilities"] = norm_resp

    if isinstance(data.get("important_qualifications"), list):
        norm_qual = []
        for item in data["important_qualifications"]:
            if isinstance(item, str) and item.strip():
                norm_qual.append({"name": item.strip(), "is_required": True, "evidence": None})
            elif isinstance(item, dict) and item.get("name"):
                item = dict(item)
                if item.get("is_required") is None:
                    item["is_required"] = True
                norm_qual.append(item)
        data["important_qualifications"] = norm_qual

    # Validate that evidence strings appear in the original job description text
    _validate_evidence(job_description_text, data)

    try:
        return JobAnalysisResponse(**data)
    except Exception as e:
        logger.warning("Job analysis schema validation failed: %s", e)
        raise MalformedResponseError(f"Job analysis schema validation failed: {e}") from e


def _validate_evidence(job_description_text: str, data: dict) -> None:
    """
    Validate that all non-empty evidence strings from the AI response
    actually occur in the original job description text (allowing for
    reasonable whitespace, case, and typographic punctuation differences).

    Raises:
        MalformedResponseError: If fabricated evidence is detected.
    """
    # Normalize the job description once
    norm_desc = _normalize_for_evidence(job_description_text)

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
        norm_evidence = _normalize_for_evidence(evidence)
        if not norm_evidence:
            continue  # Skip empty evidence after stripping
        # Check if the normalized evidence appears in the normalized job description
        if norm_evidence not in norm_desc:
            logger.warning("Job analysis evidence mismatch at %s", field_name)
            raise MalformedResponseError(
                f"Fabricated evidence detected in {field_name}: '{evidence[:80]}...' "
                f"does not appear in the original job description. "
                f"Evidence must be traceable to the input text."
            )