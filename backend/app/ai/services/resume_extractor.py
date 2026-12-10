import logging
from typing import Optional
from ..config import GROQ_GPT_OSS_MAX_OUTPUT_TOKENS
from ..providers.factory import ProviderFactory
from ..schemas.ai_schemas import ResumeExtractionRequest, ResumeExtractionResponse
from ..exceptions import MalformedResponseError
from .json_utils import (
    coerce_optional_year,
    coerce_str_list,
    ensure_list_fields,
    parse_json_object,
)

logger = logging.getLogger(__name__)

_RESUME_LIST_FIELDS = (
    "technical_skills",
    "soft_skills",
    "tools_technologies",
    "education",
    "work_experience",
    "internships",
    "projects",
    "certifications",
    "missing_information",
)

# Resume Analysis runs on Groq openai/gpt-oss-120b (see
# ProviderFactory.get_resume_analysis_provider). That model supports up to
# 65,536 output tokens on Groq (131,072-token context), and its reasoning
# tokens count against the same output budget. A dense 2-page resume JSON
# is typically 2k-4k visible tokens; 12,288 leaves generous room for
# reasoning + visible JSON without always requesting the ceiling. The
# provider clamps to min(requested, 65,536) regardless.
RESUME_MAX_TOKENS = min(12_288, GROQ_GPT_OSS_MAX_OUTPUT_TOKENS)

def extract_resume_information(
    resume_text: str,
    provider_override: Optional[str] = None
) -> ResumeExtractionResponse:
    """
    Extracts structured information from a resume using a configured Cloud AI provider.

    Args:
        resume_text: Plain text extracted from resume (PDF/DOCX).
        provider_override: Optional AI provider name.

    Returns:
        ResumeExtractionResponse: Structured resume information.

    Raises:
        ValueError: If resume_text is empty.
        MalformedResponseError: If AI response cannot be parsed as JSON.
        ... and other provider-specific exceptions.
    """
    if not resume_text or not resume_text.strip():
        raise ValueError("Resume text cannot be empty.")

    provider = ProviderFactory.get_resume_analysis_provider(provider_override)

    system_prompt = (
        "You are Skillora, an expert Resume Information Extractor. "
        "Extract detailed information from the candidate resume and return valid JSON "
        "matching the requested ResumeExtractionResponse structure. "
        "Include evidence from the text for all skills. Do not invent information. "
        "Return raw JSON without markdown code fences."
    )

    prompt = f"""
Extract the following information from the candidate resume and return ONLY valid JSON matching this exact schema:
{{
  "technical_skills": [{{"skill_name": "Python", "evidence": "exact text from resume", "category": "technical"}}],
  "soft_skills": [{{"skill_name": "Communication", "evidence": "exact text from resume", "category": "soft"}}],
  "tools_technologies": [{{"skill_name": "Docker", "evidence": "exact text from resume", "category": "tool"}}],
  "education": [{{"degree": "B.Tech in CS", "institution": "University or null", "graduation_year": 2025, "details": null}}],
  "work_experience": [{{"title": "Backend Developer", "company": "Company Name or Not specified", "start_date": "2022-01", "end_date": "Present", "is_internship": false, "description": "...", "technologies": ["Python"]}}],
  "internships": [],
  "projects": [{{"name": "Project Name", "description": "...", "technologies": [], "role": null, "link": null}}],
  "certifications": [{{"name": "Cert Name", "issuer": null, "date_obtained": null, "expiry_date": null, "credential_id": null}}],
  "missing_information": []
}}

Rules:
- Use "skill_name" (never "skill") for every item in technical_skills, soft_skills, and tools_technologies.
- Use a non-empty string for "company" in work_experience/internships (use "Not specified" if company name is absent).
- If information is missing, use an empty list [] or null.
- Never invent skills or experience not supported by the resume.

RESUME TEXT:
{resume_text}
"""

    raw_response = provider.generate_text(
        prompt=prompt,
        system_prompt=system_prompt,
        temperature=0.1,
        max_tokens=RESUME_MAX_TOKENS,
        response_format={"type": "json_object"}
    )

    try:
        data = parse_json_object(raw_response, "resume extraction")
    except MalformedResponseError as exc:
        if "must be a JSON object" in str(exc):
            raise MalformedResponseError("Resume extraction response must be a JSON object.") from exc
        logger.warning("Resume extraction JSON parse failed: %s", exc)
        raise MalformedResponseError(f"Failed to parse resume extraction JSON: {exc}. Raw: {raw_response}") from exc

    ensure_list_fields(data, _RESUME_LIST_FIELDS)
    if isinstance(data.get("missing_information"), list):
        data["missing_information"] = coerce_str_list(data["missing_information"])

    # Normalize common LLM field variations without inventing facts
    for list_key, default_cat in (
        ("technical_skills", "technical"),
        ("soft_skills", "soft"),
        ("tools_technologies", "tool"),
    ):
        items = data.get(list_key)
        if isinstance(items, list):
            normalized_items = []
            for item in items:
                if isinstance(item, dict):
                    item = dict(item)
                    if "skill_name" not in item or item.get("skill_name") is None:
                        item["skill_name"] = item.pop("skill", None) or item.pop("name", None) or ""
                    if not item.get("category"):
                        item["category"] = default_cat
                    if isinstance(item.get("evidence"), list):
                        item["evidence"] = ", ".join(coerce_str_list(item["evidence"])) or None
                    if isinstance(item.get("skill_name"), str) and item["skill_name"].strip():
                        item["skill_name"] = item["skill_name"].strip()
                        normalized_items.append(item)
                elif isinstance(item, str) and item.strip():
                    normalized_items.append({"skill_name": item.strip(), "evidence": None, "category": default_cat})
            data[list_key] = normalized_items

    if isinstance(data.get("education"), list):
        normalized_edu = []
        for entry in data["education"]:
            if isinstance(entry, str) and entry.strip():
                normalized_edu.append({"degree": entry.strip()})
            elif isinstance(entry, dict):
                entry = dict(entry)
                if not entry.get("degree"):
                    if entry.get("institution") or entry.get("details"):
                        entry["degree"] = "Not specified"
                    else:
                        continue
                if "graduation_year" in entry:
                    entry["graduation_year"] = coerce_optional_year(entry.get("graduation_year"))
                normalized_edu.append(entry)
        data["education"] = normalized_edu

    for exp_key, default_is_internship in (("work_experience", False), ("internships", True)):
        entries = data.get(exp_key)
        if isinstance(entries, list):
            normalized_exp = []
            for entry in entries:
                if isinstance(entry, dict):
                    entry = dict(entry)
                    if not entry.get("company"):
                        entry["company"] = "Not specified"
                    if not entry.get("title"):
                        entry["title"] = "Not specified"
                    if entry.get("is_internship") is None:
                        entry["is_internship"] = default_is_internship
                    if "technologies" in entry:
                        entry["technologies"] = coerce_str_list(entry.get("technologies"))
                    for str_field in ("start_date", "end_date"):
                        val = entry.get(str_field)
                        if isinstance(val, (int, float)) and not isinstance(val, bool):
                            entry[str_field] = str(int(val))
                    normalized_exp.append(entry)
            data[exp_key] = normalized_exp

    if isinstance(data.get("projects"), list):
        normalized_proj = []
        for entry in data["projects"]:
            if isinstance(entry, str) and entry.strip():
                normalized_proj.append({"name": entry.strip()})
            elif isinstance(entry, dict):
                entry = dict(entry)
                if not entry.get("name"):
                    if entry.get("description") or entry.get("technologies"):
                        entry["name"] = "Untitled Project"
                    else:
                        continue
                if "technologies" in entry:
                    entry["technologies"] = coerce_str_list(entry.get("technologies"))
                normalized_proj.append(entry)
        data["projects"] = normalized_proj

    if isinstance(data.get("certifications"), list):
        normalized_certs = []
        for entry in data["certifications"]:
            if isinstance(entry, str) and entry.strip():
                normalized_certs.append({"name": entry.strip()})
            elif isinstance(entry, dict):
                entry = dict(entry)
                if not entry.get("name"):
                    continue
                for str_field in ("date_obtained", "expiry_date"):
                    val = entry.get(str_field)
                    if isinstance(val, (int, float)) and not isinstance(val, bool):
                        entry[str_field] = str(int(val))
                normalized_certs.append(entry)
        data["certifications"] = normalized_certs

    try:
        return ResumeExtractionResponse(**data)
    except Exception as e:
        logger.warning("Resume extraction schema validation failed: %s", e)
        raise MalformedResponseError(f"Resume extraction schema validation failed: {e}") from e
