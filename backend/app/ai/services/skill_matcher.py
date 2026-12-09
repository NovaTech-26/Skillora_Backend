"""Skill matcher engine for Skillora Day 4.

Deterministic Python-based skill matching between a resume analysis and a job analysis.
No LLM or cloud API calls are required. Uses conservative synonym matching and
carefully curated rules to avoid false positives (e.g., Java vs JavaScript, C vs C++).

The matching preserves:
- Required/preferred classification from the actual Day 3 job schema
- Required = high, preferred = medium, optional = low priority
- Evidence-based matching: a skill name alone without supporting evidence
  must not automatically produce matched status
- Skill distinctions: C, C++, C#, Java, JavaScript, .NET, Node.js, React Native remain distinct
- Three statuses: matched, partial, missing
"""

import re
from typing import List, Optional, Dict, Any, Tuple

from ..schemas.ai_schemas import (
    JobAnalysisResponse,
    ResumeExtractionResponse,
)
from ..schemas.skill_match_schemas import (
    SkillMatchItem,
    SkillMatchSummary,
    SkillMatchResponse,
)


# ---------------------------------------------------------------------------
# Conservative synonym dictionary — only genuinely equivalent names.
# Maps a canonical name to a tuple of known aliases.
# These are names that are functionally interchangeable in typical usage.
# ---------------------------------------------------------------------------
SYNONYM_MAP: Dict[str, tuple[str, ...]] = {
    # SQL databases
    "postgresql": ("postgres", "pgsql"),
    "mysql": ("my sql",),
    "sqlite": ("sqlite",),
    # Web frameworks
    "django": ("django",),
    "fastapi": ("fastapi",),
    "flask": ("flask",),
    "spring": ("spring",),
    "express": ("express",),
    # Languages
    "python": ("python",),
    "javascript": ("javascript",),
    "typescript": ("typescript",),
    "java": ("java",),
    "c": ("c",),
    "c++": ("c++",),
    "c#": ("c#",),
    "go": ("go",),
    "rust": ("rust",),
    # Cloud / devops
    "aws": ("amazon web services", "aws",),
    "docker": ("docker",),
    "kubernetes": ("kubernetes",),
    "git": ("git",),
}


def _normalize_skill_name(name: str) -> str:
    """Normalize a skill name while preserving meaningful technical symbols.

    Rules:
    - Strip leading/trailing whitespace.
    - Collapse runs of internal whitespace to single space.
    - Convert to lowercase for consistent matching (preserve original in output).
    - Preserve technical distinctions (C/C++, Java/JavaScript, etc.) because
      their normalized forms remain distinct: "c", "c++", "c#", "java", "javascript".
    - Do NOT strip dots, plus signs, number signs, or hyphens that are technically significant.
    """
    if not isinstance(name, str):
        return ""
    s = name.strip().lower()
    # Collapse runs of whitespace inside the string
    s = re.sub(r'\s+', ' ', s)
    return s


def _extract_skill_attrs(item: Any) -> tuple[Optional[str], Optional[str], str]:
    """Extract skill_name, evidence, category from dict or Pydantic model."""
    if isinstance(item, dict):
        return item.get("skill_name"), item.get("evidence"), item.get("category", "technical")
    elif hasattr(item, "skill_name"):
        return getattr(item, "skill_name", None), getattr(item, "evidence", None), getattr(item, "category", "technical")
    return None, None, "technical"


def _load_resume_skills(resume: ResumeExtractionResponse) -> Dict[str, dict]:
    """Load all resume skill names (technical + tools + soft) into a normalized lookup.

    Returns a dict: normalized_skill_name -> {"original": str, "evidence": Optional[str], "category": str}
    """
    lookup: Dict[str, dict] = {}

    # Technical skills from Day 2 extraction
    for skill in getattr(resume, "technical_skills", []) or []:
        name_raw, evidence, category = _extract_skill_attrs(skill)
        if not name_raw:
            continue
        name = _normalize_skill_name(name_raw)
        if not name:
            continue
        lookup[name] = {
            "original": name_raw,
            "evidence": evidence,
            "category": category,
        }

    # Tools / technologies
    for skill in getattr(resume, "tools_technologies", []) or []:
        name_raw, evidence, category = _extract_skill_attrs(skill)
        if not name_raw:
            continue
        name = _normalize_skill_name(name_raw)
        if not name:
            continue
        if name not in lookup:
            lookup[name] = {
                "original": name_raw,
                "evidence": evidence,
                "category": category or "tool",
            }

    # Soft skills
    for skill in getattr(resume, "soft_skills", []) or []:
        name_raw, evidence, category = _extract_skill_attrs(skill)
        if not name_raw:
            continue
        name = _normalize_skill_name(name_raw)
        if not name:
            continue
        if name not in lookup:
            lookup[name] = {
                "original": name_raw,
                "evidence": evidence,
                "category": category or "soft",
            }

    return lookup


def _load_job_skills(job: JobAnalysisResponse) -> List[dict]:
    """Load all job skill requirements from the Day 3 job analysis schema.

    Returns a list of dicts with:
      skill_name, is_required, evidence, category, priority (derived)
    """
    evaluations: List[dict] = []

    def _extract_job_skill(item: Any, default_required: bool) -> Optional[dict]:
        """Extract attributes from dict or Pydantic JobSkillEvidence model."""
        if isinstance(item, dict):
            return {
                "skill_name": item.get("skill_name", ""),
                "is_required": item.get("is_required", default_required),
                "evidence": item.get("evidence"),
                "category": item.get("category", "technical"),
            }
        elif hasattr(item, "skill_name"):
            return {
                "skill_name": getattr(item, "skill_name", ""),
                "is_required": getattr(item, "is_required", default_required),
                "evidence": getattr(item, "evidence", None),
                "category": getattr(item, "category", "technical"),
            }
        return None

    # Required technical skills
    for skill in getattr(job, "required_technical_skills", []) or []:
        parsed = _extract_job_skill(skill, default_required=True)
        if parsed and parsed["skill_name"]:
            parsed["priority"] = "high"
            evaluations.append(parsed)

    # Preferred technical skills
    for skill in getattr(job, "preferred_technical_skills", []) or []:
        parsed = _extract_job_skill(skill, default_required=False)
        if parsed and parsed["skill_name"]:
            parsed["priority"] = "medium"
            evaluations.append(parsed)

    # Soft skills from job analysis
    for skill in getattr(job, "soft_skills", []) or []:
        parsed = _extract_job_skill(skill, default_required=True)
        if parsed and parsed["skill_name"]:
            parsed["priority"] = "high" if parsed["is_required"] else "medium"
            evaluations.append(parsed)

    # Tools & technologies from job analysis
    for skill in getattr(job, "tools_technologies", []) or []:
        parsed = _extract_job_skill(skill, default_required=True)
        if parsed and parsed["skill_name"]:
            parsed["priority"] = "high" if parsed["is_required"] else "medium"
            evaluations.append(parsed)

    return evaluations


def _resolve_alias(
    normalized_name: str, resume_lookup: Dict[str, dict]
) -> Tuple[Optional[dict], bool]:
    """Check if normalized_name matches a resume skill directly or via synonym.

    Returns (matched_resume_skill_dict, is_synonym_match).
    is_synonym_match is True if the match came from SYNONYM_MAP,
    False if it was an exact normalized name match.
    """
    # Direct normalized match (exact)
    if normalized_name in resume_lookup:
        return resume_lookup[normalized_name], False

    # Synonym expansion
    for canonical, aliases in SYNONYM_MAP.items():
        if normalized_name == canonical:
            for alias in aliases:
                if alias in resume_lookup:
                    return resume_lookup[alias], True
        for alias in aliases:
            if normalized_name == alias and canonical in resume_lookup:
                return resume_lookup[canonical], True

    return None, False


def _classify_status(
    job_skill: dict,
    resume_skill: Optional[dict],
    is_synonym_match: bool,
    has_resume_evidence: bool,
) -> tuple[str, str]:
    """Determine status and explanation for a single job skill vs resume.

    Rules (in priority order):
    1. No resume skill found -> missing
    2. Resume skill found with evidence AND exact match -> matched
    3. Resume skill found with evidence AND synonym match -> partial
       (related but not exact required skill)
    4. Resume skill found but no evidence -> missing (conservative)
    """
    if resume_skill is None:
        return "missing", f"No resume evidence for {job_skill['skill_name']}"

    if not has_resume_evidence:
        return "missing", f"Skill {job_skill['skill_name']} mentioned but without supporting evidence"

    # Has evidence — determine if exact or synonym match
    if not is_synonym_match:
        # Exact match with evidence
        return "matched", f"Resume evidence supports {job_skill['skill_name']}: {resume_skill.get('evidence')}"

    # Synonym match with evidence — partial (related but not exact required skill)
    return "partial", f"Resume has related skill {resume_skill.get('original')}: {resume_skill.get('evidence')}"


def _determine_priority(is_required: bool, explicit_priority: Optional[str] = None) -> str:
    """Determine priority based on required/preferred classification.

    Rules:
    - Required = high
    - Preferred = medium
    """
    if explicit_priority:
        return explicit_priority
    if is_required:
        return "high"
    return "medium"


def match_resume_to_job(
    resume: ResumeExtractionResponse,
    job: JobAnalysisResponse,
) -> SkillMatchResponse:
    """Match resume skills against job requirements.

    Deterministic Python logic. No LLM or cloud API calls.

    Key rules:
    - Exact normalized skill match + evidence -> "matched"
    - Synonym match (from conservative SYNONYM_MAP) + evidence -> "partial"
    - No matching skill with evidence -> "missing"
    - Skill name alone without evidence never produces "matched"
    - Java vs JavaScript, React vs React Native, C vs C++ remain distinct
      because their normalized forms differ.

    Args:
        resume: ResumeExtractionResponse from Day 2 resume extraction.
        job: JobAnalysisResponse from Day 3 job analysis.

    Returns:
        SkillMatchResponse with per-skill evaluations and overall summary.
    """
    resume_lookup = _load_resume_skills(resume)
    job_skills = _load_job_skills(job)

    evaluations: List[SkillMatchItem] = []
    matched_count = 0
    partial_count = 0
    missing_count = 0
    required_matched = 0
    required_missing = 0
    preferred_matched = 0
    preferred_missing = 0
    strengths: List[str] = []
    weaknesses: List[str] = []
    recommendations: List[str] = []

    for job_skill in job_skills:
        skill_name = job_skill["skill_name"]
        is_required = job_skill["is_required"]

        normalized = _normalize_skill_name(skill_name)
        resume_skill, is_synonym_match = _resolve_alias(normalized, resume_lookup)
        has_resume_evidence = resume_skill is not None and bool(resume_skill.get("evidence"))

        status, explanation = _classify_status(
            job_skill, resume_skill, is_synonym_match, has_resume_evidence
        )
        priority = _determine_priority(is_required, job_skill.get("priority"))

        evaluation = SkillMatchItem(
            skill_name=skill_name,
            status=status,
            priority=priority,
            evidence=resume_skill.get("evidence") if status in ("matched", "partial") else None,
            explanation=explanation,
            is_required=is_required,
            category=job_skill["category"],
        )
        evaluations.append(evaluation)

        if status == "matched":
            matched_count += 1
            if is_required:
                required_matched += 1
                if skill_name not in strengths:
                    strengths.append(skill_name)
            else:
                preferred_matched += 1
        elif status == "partial":
            partial_count += 1
        elif status == "missing":
            missing_count += 1
            if is_required:
                required_missing += 1
                if skill_name not in weaknesses:
                    weaknesses.append(skill_name)
            else:
                preferred_missing += 1

    total = len(job_skills)
    match_score = round((matched_count / total) * 100, 1) if total > 0 else 0.0

    if required_missing:
        recommendations.append(
            f"Address {required_missing} missing required skill(s): {', '.join(set(weaknesses))}"
        )
    if preferred_missing:
        recommendations.append(
            f"Consider developing experience in {preferred_missing} preferred skill(s)"
        )
    if matched_count == total and total > 0:
        recommendations.append("All job skill requirements matched successfully!")

    summary = SkillMatchSummary(
        total_job_skills=total,
        matched_skills=matched_count,
        partially_matched_skills=partial_count,
        missing_skills=missing_count,
        required_skills_matched=required_matched,
        required_skills_missing=required_missing,
        preferred_skills_matched=preferred_matched,
        preferred_skills_missing=preferred_missing,
    )

    return SkillMatchResponse(
        match_score=match_score,
        skill_evaluations=evaluations,
        summary=summary,
        strengths=strengths,
        weaknesses=weaknesses,
        recommendations=recommendations,
    )
