"""Skillora AI Integration Interface (Day 7).

This module provides a clean, independent interface for the FastAPI backend
to access Skillora AI services.
"""

from typing import List, Optional, Any

# Import internal services and response schemas
from .services.resume_extractor import extract_resume_information as _extract_resume
from .services.job_analyzer import analyze_job_description as _analyze_job
from .services.skill_matcher import match_resume_to_job as _match_skills
from .services.career_scorer import calculate_career_readiness as _score_career
from .services.roadmap_generator import generate_learning_roadmap as _generate_roadmap
from .services.interview_service import (
    generate_interview_questions as _generate_questions,
    evaluate_interview_answer as _evaluate_answer
)

# Schemas for API interface
from .schemas.ai_schemas import (
    ResumeExtractionResponse,
    JobAnalysisResponse,
)
from .schemas.skill_match_schemas import SkillMatchResponse
from .schemas.career_score_schemas import CareerScoreResponse
from .schemas.day6_schemas import (
    LearningRoadmapRequest,
    LearningRoadmapResponse,
    InterviewQuestionsRequest,
    InterviewQuestionsResponse,
    InterviewEvaluationRequest,
    InterviewEvaluationResponse,
)

# =====================================================================
# Public Integration Interface
# =====================================================================

def extract_resume_information(resume_text: str) -> ResumeExtractionResponse:
    """Extracts structured information from resume text."""
    return _extract_resume(resume_text)

def analyze_job_description(job_text: str) -> JobAnalysisResponse:
    """Analyzes job description and extracts requirements."""
    return _analyze_job(job_text)

def match_resume_to_job(resume_data: ResumeExtractionResponse, job_data: JobAnalysisResponse) -> SkillMatchResponse:
    """Matches resume skills to job requirements."""
    return _match_skills(resume_data, job_data)

def calculate_career_readiness(
    resume_data: ResumeExtractionResponse,
    job_data: JobAnalysisResponse,
    match_data: SkillMatchResponse
) -> CareerScoreResponse:
    """Calculates deterministic career readiness score."""
    return _score_career(resume_data, job_data, match_data)

def generate_learning_roadmap(match_data: SkillMatchResponse, job_data: JobAnalysisResponse) -> LearningRoadmapResponse:
    """Generates an actionable learning roadmap."""
    missing = [g.skill_name for g in match_data.skill_evaluations if g.status == "missing" and g.is_required]
    partial = [g.skill_name for g in match_data.skill_evaluations if g.status == "partial"]

    request = LearningRoadmapRequest(
        missing_skills=missing,
        partially_matched_skills=partial,
        job_title=job_data.job_title or "Target Role"
    )
    return _generate_roadmap(request)

def generate_interview_questions(job_data: JobAnalysisResponse) -> InterviewQuestionsResponse:
    """Generates job-specific interview questions."""
    request = InterviewQuestionsRequest(
        job_title=job_data.job_title or "Target Role",
        job_description=job_data.analysis_notes or "No description",
        candidate_skills=[],
        missing_skills=[]
    )
    return _generate_questions(request)

def evaluate_interview_answer(question: str, answer: str, expected_points: List[str]) -> InterviewEvaluationResponse:
    """Evaluates candidate answer against expected points."""
    request = InterviewEvaluationRequest(
        question=question,
        candidate_answer=answer,
        job_title="Target Role",  # derived from context or default
        expected_answer_points=expected_points
    )
    return _evaluate_answer(request)
