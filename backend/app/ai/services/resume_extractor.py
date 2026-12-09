import json
from typing import Optional
from ..providers.factory import ProviderFactory
from ..schemas.ai_schemas import ResumeExtractionRequest, ResumeExtractionResponse
from ..exceptions import MalformedResponseError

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

    provider = ProviderFactory.get_provider(provider_override)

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
        response_format={"type": "json_object"}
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
        raise MalformedResponseError(f"Failed to parse resume extraction JSON: {e}. Raw: {raw_response}")

    if not isinstance(data, dict):
        raise MalformedResponseError("Resume extraction response must be a JSON object.")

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
                    if "skill_name" not in item:
                        item["skill_name"] = item.pop("skill", None) or item.pop("name", None) or ""
                    item.setdefault("category", default_cat)
                    if item.get("skill_name"):
                        normalized_items.append(item)
                elif isinstance(item, str) and item.strip():
                    normalized_items.append({"skill_name": item.strip(), "evidence": None, "category": default_cat})
            data[list_key] = normalized_items

    for exp_key in ("work_experience", "internships"):
        entries = data.get(exp_key)
        if isinstance(entries, list):
            for entry in entries:
                if isinstance(entry, dict):
                    if not entry.get("company"):
                        entry["company"] = "Not specified"
                    if not entry.get("title"):
                        entry["title"] = "Not specified"

    try:
        return ResumeExtractionResponse(**data)
    except Exception as e:
        raise MalformedResponseError(f"Resume extraction schema validation failed: {e}") from e
