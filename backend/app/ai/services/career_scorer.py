"""Career readiness scoring engine for Skillora Day 5.

Deterministic Python-based scoring using Day 2 resume extraction, Day 3 job analysis,
and Day 4 skill matching outputs. No LLM or cloud API calls for scoring.

Scoring weights (configurable, documented):
- Technical Skills: 40% (from Day 4 skill matching)
- Experience: 30% (years match + relevance)
- Qualifications: 20% (education + certifications)
- Soft Skills/Other: 10% (from skill matching + resume evidence)

All scores are 0-100. Component scores are weighted and summed for overall.
"""

import math
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime

from ..schemas.ai_schemas import (
    ResumeExtractionResponse,
    JobAnalysisResponse,
    ExperienceEntry,
    EducationEntry,
    CertificationEntry,
    JobSkillEvidence,
    JobEducationRequirement,
    JobExperienceRequirement,
    JobQualification,
)
from ..schemas.skill_match_schemas import SkillMatchResponse, SkillMatchItem
from ..schemas.career_score_schemas import CareerScoreResponse, ScoreComponent


# ---------------------------------------------------------------------------
# Scoring Weights (documented constants)
# ---------------------------------------------------------------------------
WEIGHT_TECHNICAL_SKILLS = 0.40
WEIGHT_EXPERIENCE = 0.30
WEIGHT_QUALIFICATIONS = 0.20
WEIGHT_SOFT_SKILLS = 0.10

# Validate weights sum to 1.0
assert abs(WEIGHT_TECHNICAL_SKILLS + WEIGHT_EXPERIENCE + WEIGHT_QUALIFICATIONS + WEIGHT_SOFT_SKILLS - 1.0) < 1e-9


def _parse_date(date_str: Optional[str]) -> Optional[datetime]:
    """Parse date string in YYYY-MM, YYYY, or 'Present' format."""
    if not date_str or not isinstance(date_str, str):
        return None
    s = date_str.strip().lower()
    if s in ("present", "current", "now"):
        return datetime.now()
    # Try YYYY-MM
    for fmt in ("%Y-%m", "%Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _calculate_experience_years(experiences: List[ExperienceEntry]) -> float:
    """Calculate total years of full-time experience from work_experience entries."""
    total_months = 0.0
    for exp in experiences:
        if exp.is_internship:
            continue
        start = _parse_date(exp.start_date)
        end = _parse_date(exp.end_date)
        if start and end:
            months = (end.year - start.year) * 12 + (end.month - start.month)
            if months > 0:
                total_months += months
    return round(total_months / 12.0, 1)


def _get_highest_education_level(education: List[EducationEntry]) -> str:
    """Get highest degree level from education entries."""
    level_map = {
        "phd": 5, "doctorate": 5,
        "master": 4, "msc": 4, "m.s": 4, "m.tech": 4, "mba": 4, "m.e": 4,
        "bachelor": 3, "b.tech": 3, "b.e": 3, "b.sc": 3, "b.s": 3, "b.a": 3,
        "associate": 2, "diploma": 2,
        "high school": 1, "secondary": 1,
    }
    highest = 0
    highest_name = "Unknown"
    for edu in education:
        degree = (edu.degree or "").lower()
        for key, level in level_map.items():
            if key in degree and level > highest:
                highest = level
                highest_name = edu.degree
    return highest_name


def _education_meets_requirement(
    candidate_education: List[EducationEntry],
    job_requirements: List[JobEducationRequirement]
) -> Tuple[float, List[str]]:
    """Score education match (0-100) with details."""
    if not job_requirements:
        return 100.0, ["No specific education requirements in job description"]

    candidate_levels = []
    for edu in candidate_education:
        degree = (edu.degree or "").lower()
        if any(k in degree for k in ["phd", "doctorate"]):
            candidate_levels.append(5)
        elif any(k in degree for k in ["master", "msc", "mba", "m.tech", "m.e"]):
            candidate_levels.append(4)
        elif any(k in degree for k in ["bachelor", "b.tech", "b.e", "b.sc", "b.s", "b.a"]):
            candidate_levels.append(3)
        elif any(k in degree for k in ["associate", "diploma"]):
            candidate_levels.append(2)
        else:
            candidate_levels.append(1)

    max_candidate = max(candidate_levels) if candidate_levels else 0

    # Check each requirement
    details = []
    met_count = 0
    for req in job_requirements:
        req_degree = (req.degree or "").lower()
        req_level = 0
        if any(k in req_degree for k in ["phd", "doctorate"]):
            req_level = 5
        elif any(k in req_degree for k in ["master", "msc", "mba", "m.tech", "m.e"]):
            req_level = 4
        elif any(k in req_degree for k in ["bachelor", "b.tech", "b.e", "b.sc", "b.s", "b.a"]):
            req_level = 3
        elif any(k in req_degree for k in ["associate", "diploma"]):
            req_level = 2
        else:
            req_level = 1

        if max_candidate >= req_level:
            met_count += 1
            details.append(f"Meets: {req.degree} (candidate: {_get_highest_education_level(candidate_education)})")
        else:
            details.append(f"Below requirement: {req.degree} (candidate: {_get_highest_education_level(candidate_education)})")

    score = round((met_count / len(job_requirements)) * 100, 1) if job_requirements else 100.0
    return score, details


def _certifications_match(
    candidate_certs: List[CertificationEntry],
    job_qualifications: List[JobQualification]
) -> Tuple[float, List[str]]:
    """Score certification match (0-100) with details."""
    if not job_qualifications:
        return 100.0, ["No specific certification requirements in job description"]

    candidate_cert_names = [c.name.lower() for c in candidate_certs]
    details = []
    met_count = 0

    for qual in job_qualifications:
        qual_name = (qual.name or "").lower()
        matched = any(qual_name in cert or cert in qual_name for cert in candidate_cert_names)
        if matched:
            met_count += 1
            details.append(f"Has: {qual.name}")
        else:
            details.append(f"Missing: {qual.name} ({'required' if qual.is_required else 'preferred'})")

    score = round((met_count / len(job_qualifications)) * 100, 1) if job_qualifications else 100.0
    return score, details


def _experience_score(
    resume: ResumeExtractionResponse,
    job: JobAnalysisResponse
) -> Tuple[float, List[str]]:
    """Score experience match (0-100) based on years and relevance."""
    details = []

    # Total years of full-time experience
    total_years = _calculate_experience_years(resume.work_experience)
    details.append(f"Total full-time experience: {total_years} years")

    # Job requirements
    exp_reqs = job.experience_requirements or []
    if not exp_reqs:
        # No explicit requirement - score based on having some experience
        # Conservative: any full-time experience with no requirement = 60 (junior baseline)
        if total_years >= 5:
            return 100.0, details + ["5+ years experience (senior level, no explicit requirement)"]
        elif total_years >= 1:
            return 60.0, details + ["1+ years experience (junior level, no explicit requirement)"]
        else:
            return 30.0, details + ["Limited full-time experience"]

    # Check against requirements
    required_years_list = [r.years_required for r in exp_reqs if r.years_required is not None]
    preferred_years_list = [r.years_preferred for r in exp_reqs if r.years_preferred is not None]

    max_required = max(required_years_list) if required_years_list else 0
    max_preferred = max(preferred_years_list) if preferred_years_list else 0

    if total_years >= max_preferred and max_preferred > 0:
        score = 100.0
        details.append(f"Exceeds preferred ({max_preferred} years)")
    elif total_years >= max_required and max_required > 0:
        score = 85.0
        details.append(f"Meets required ({max_required} years)")
    elif total_years >= max_required * 0.75:
        score = 60.0
        details.append(f"Close to required ({max_required} years)")
    elif total_years >= max_required * 0.5:
        score = 40.0
        details.append(f"Below required ({max_required} years)")
    else:
        score = 20.0
        details.append(f"Significantly below required ({max_required} years)")

    # Bonus for relevant domain experience
    job_title = (job.job_title or "").lower()
    relevant_domains = ["ai", "ml", "machine learning", "career", "hr", "edtech"]
    has_relevant = any(domain in job_title for domain in relevant_domains)
    if has_relevant:
        # Check resume for domain keywords
        resume_text = " ".join([
            exp.description or "" for exp in resume.work_experience
        ]).lower()
        if any(domain in resume_text for domain in relevant_domains):
            score = min(100.0, score + 5.0)
            details.append("Relevant domain experience bonus")

    return round(score, 1), details


def _technical_skill_score(
    skill_match: SkillMatchResponse
) -> Tuple[float, List[str]]:
    """Score technical skills based on Day 4 matching results."""
    details = []
    summary = skill_match.summary

    total = summary.total_job_skills
    if total == 0:
        return 100.0, ["No technical skill requirements in job description"]

    # Weighted by priority: required (high) vs preferred (medium)
    required_total = summary.required_skills_matched + summary.required_skills_missing
    preferred_total = summary.preferred_skills_matched + summary.preferred_skills_missing

    if required_total > 0:
        required_pct = (summary.required_skills_matched / required_total) * 100
        details.append(f"Required skills: {summary.required_skills_matched}/{required_total} matched ({required_pct:.1f}%)")
    else:
        required_pct = 100.0
        details.append("No required skills specified")

    if preferred_total > 0:
        preferred_pct = (summary.preferred_skills_matched / preferred_total) * 100
        details.append(f"Preferred skills: {summary.preferred_skills_matched}/{preferred_total} matched ({preferred_pct:.1f}%)")
    else:
        preferred_pct = 100.0
        details.append("No preferred skills specified")

    # Combined score: required weighted 2x preferred
    if required_total + preferred_total > 0:
        combined = ((required_pct * 2 * required_total) + (preferred_pct * preferred_total)) / (2 * required_total + preferred_total)
    else:
        combined = 100.0

    details.append(f"Combined technical skill match: {combined:.1f}%")
    return round(combined, 1), details


def _soft_skill_score(
    skill_match: SkillMatchResponse,
    resume: ResumeExtractionResponse
) -> Tuple[float, List[str]]:
    """Score soft skills from skill matching and resume evidence."""
    details = []

    # Extract soft skill evaluations from skill match
    soft_evals = [e for e in skill_match.skill_evaluations if e.category == "soft"]

    if not soft_evals:
        # Fallback: check resume for soft skills evidence
        resume_soft = [s for s in resume.soft_skills if s.evidence]
        if resume_soft:
            return 70.0, ["Resume has soft skills with evidence, but job didn't specify soft skill requirements"]
        return 50.0, ["No soft skill requirements in job, no soft skills evidenced in resume"]

    matched = sum(1 for e in soft_evals if e.status == "matched")
    total = len(soft_evals)
    pct = round((matched / total) * 100, 1) if total > 0 else 0.0

    details.append(f"Soft skills matched: {matched}/{total} ({pct}%)")
    for e in soft_evals:
        details.append(f"  - {e.skill_name}: {e.status} ({e.evidence or 'no evidence'})")

    return pct, details


def _build_strengths(
    skill_match: SkillMatchResponse,
    resume: ResumeExtractionResponse,
    job: JobAnalysisResponse,
    component_scores: Dict[str, float]
) -> List[str]:
    """Generate strengths list."""
    strengths = []

    # From skill matching
    strengths.extend(skill_match.strengths)

    # Experience strength
    total_years = _calculate_experience_years(resume.work_experience)
    if total_years >= 5:
        strengths.append(f"Strong experience ({total_years} years full-time)")

    # Education strength
    highest_edu = _get_highest_education_level(resume.education)
    if highest_edu != "Unknown":
        strengths.append(f"Education: {highest_edu}")

    # Certification strength
    if resume.certifications:
        cert_names = [c.name for c in resume.certifications[:3]]
        strengths.append(f"Certifications: {', '.join(cert_names)}")

    # High component scores
    if component_scores.get("technical_skill_score", 0) >= 80:
        strengths.append("Strong technical skill alignment")
    if component_scores.get("experience_score", 0) >= 80:
        strengths.append("Experience meets or exceeds requirements")
    if component_scores.get("qualification_score", 0) >= 80:
        strengths.append("Qualifications well-aligned with job")

    return strengths[:8]  # Limit


def _build_weaknesses(
    skill_match: SkillMatchResponse,
    resume: ResumeExtractionResponse,
    job: JobAnalysisResponse,
    component_scores: Dict[str, float]
) -> List[str]:
    """Generate weaknesses list."""
    weaknesses = []

    # From skill matching
    weaknesses.extend(skill_match.weaknesses)

    # Missing required skills detail
    for eval_item in skill_match.skill_evaluations:
        if eval_item.status == "missing" and eval_item.is_required:
            if eval_item.skill_name not in weaknesses:
                weaknesses.append(f"Missing required skill: {eval_item.skill_name}")

    # Experience gap
    total_years = _calculate_experience_years(resume.work_experience)
    exp_reqs = job.experience_requirements or []
    for req in exp_reqs:
        if req.years_required and total_years < req.years_required:
            weaknesses.append(f"Experience gap: {total_years} years vs {req.years_required} required")
            break

    # Education gap
    edu_score = component_scores.get("qualification_score", 100)
    if edu_score < 70:
        highest_edu = _get_highest_education_level(resume.education)
        weaknesses.append(f"Education may not meet requirements (highest: {highest_edu})")

    # Certification gaps
    for qual in job.important_qualifications or []:
        if qual.is_required:
            candidate_certs = [c.name.lower() for c in resume.certifications]
            if not any(qual.name.lower() in c or c in qual.name.lower() for c in candidate_certs):
                weaknesses.append(f"Missing required certification: {qual.name}")

    return weaknesses[:8]  # Limit


def _build_improvement_suggestions(
    skill_match: SkillMatchResponse,
    resume: ResumeExtractionResponse,
    job: JobAnalysisResponse,
    component_scores: Dict[str, float]
) -> List[str]:
    """Generate actionable improvement suggestions."""
    suggestions = []

    # From skill matching
    suggestions.extend(skill_match.recommendations)

    # Technical skills
    tech_score = component_scores.get("technical_skill_score", 0)
    if tech_score < 70:
        missing_required = [e.skill_name for e in skill_match.skill_evaluations
                           if e.status == "missing" and e.is_required]
        if missing_required:
            suggestions.append(f"Prioritize learning: {', '.join(missing_required[:3])}")

    # Experience
    exp_score = component_scores.get("experience_score", 0)
    if exp_score < 70:
        total_years = _calculate_experience_years(resume.work_experience)
        req_years = max([r.years_required for r in (job.experience_requirements or []) if r.years_required], default=0)
        if req_years > total_years:
            suggestions.append(f"Gain {req_years - total_years} more years of relevant experience")

    # Education
    qual_score = component_scores.get("qualification_score", 0)
    if qual_score < 70:
        suggestions.append("Consider pursuing higher education or relevant certifications")

    # Certifications
    for qual in job.important_qualifications or []:
        if qual.is_required:
            candidate_certs = [c.name.lower() for c in resume.certifications]
            if not any(qual.name.lower() in c or c in qual.name.lower() for c in candidate_certs):
                suggestions.append(f"Obtain certification: {qual.name}")

    # Soft skills
    soft_score = component_scores.get("soft_skill_score", 0)
    if soft_score < 70:
        suggestions.append("Develop and document soft skills (communication, leadership, problem-solving)")

    # Resume evidence improvement
    skills_without_evidence = []
    for skill_list in [resume.technical_skills, resume.tools_technologies, resume.soft_skills]:
        for s in skill_list:
            if not s.evidence:
                skills_without_evidence.append(s.skill_name)
    if skills_without_evidence:
        suggestions.append(f"Add evidence to resume for: {', '.join(skills_without_evidence[:3])}")

    return suggestions[:8]  # Limit


def calculate_career_readiness(
    resume: ResumeExtractionResponse,
    job: JobAnalysisResponse,
    skill_match: SkillMatchResponse
) -> CareerScoreResponse:
    """Calculate deterministic career readiness score.

    Args:
        resume: ResumeExtractionResponse from Day 2 extraction.
        job: JobAnalysisResponse from Day 3 job analysis.
        skill_match: SkillMatchResponse from Day 4 skill matching.

    Returns:
        CareerScoreResponse with overall score, component scores, and explanations.

    Algorithm:
    1. Technical Skill Score (40%): From Day 4 skill matching, weighted by required/preferred
    2. Experience Score (30%): Years of experience vs job requirements + domain relevance
    3. Qualification Score (20%): Education level match + certification match
    4. Soft Skills Score (10%): From skill matching + resume evidence

    Overall = sum(component_score * weight)

    All scores 0-100. Missing evidence treated as gap, not zero.
    """
    # Compute each component
    tech_score, tech_details = _technical_skill_score(skill_match)
    exp_score, exp_details = _experience_score(resume, job)
    edu_score, edu_details = _education_meets_requirement(resume.education, job.education_requirements or [])
    cert_score, cert_details = _certifications_match(resume.certifications, job.important_qualifications or [])
    qual_score = round((edu_score * 0.6 + cert_score * 0.4), 1)  # Education weighted more
    qual_details = edu_details + cert_details
    soft_score, soft_details = _soft_skill_score(skill_match, resume)

    component_scores = {
        "technical_skill_score": tech_score,
        "experience_score": exp_score,
        "qualification_score": qual_score,
        "soft_skill_score": soft_score,
    }

    # Weighted overall
    overall = round(
        tech_score * WEIGHT_TECHNICAL_SKILLS +
        exp_score * WEIGHT_EXPERIENCE +
        qual_score * WEIGHT_QUALIFICATIONS +
        soft_score * WEIGHT_SOFT_SKILLS,
        1
    )

    # Build component objects for explainability
    components = [
        ScoreComponent(
            name="Technical Skills",
            score=tech_score,
            weight=WEIGHT_TECHNICAL_SKILLS,
            explanation=f"Based on Day 4 skill matching: {tech_score}% match across required and preferred skills",
            details=tech_details,
        ),
        ScoreComponent(
            name="Experience",
            score=exp_score,
            weight=WEIGHT_EXPERIENCE,
            explanation=f"Years of experience vs job requirements: {exp_score}%",
            details=exp_details,
        ),
        ScoreComponent(
            name="Qualifications",
            score=qual_score,
            weight=WEIGHT_QUALIFICATIONS,
            explanation=f"Education ({edu_score}%) and certification ({cert_score}%) alignment",
            details=qual_details,
        ),
        ScoreComponent(
            name="Soft Skills",
            score=soft_score,
            weight=WEIGHT_SOFT_SKILLS,
            explanation=f"Soft skill match from job requirements: {soft_score}%",
            details=soft_details,
        ),
    ]

    # Build insights
    strengths = _build_strengths(skill_match, resume, job, component_scores)
    weaknesses = _build_weaknesses(skill_match, resume, job, component_scores)
    suggestions = _build_improvement_suggestions(skill_match, resume, job, component_scores)

    return CareerScoreResponse(
        overall_score=overall,
        technical_skill_score=tech_score,
        qualification_score=qual_score,
        experience_score=exp_score,
        components=components,
        strengths=strengths,
        weaknesses=weaknesses,
        improvement_suggestions=suggestions,
    )