"""AI Integration Service for Skillora Backend.

This module integrates Rupkatha's AI module with the FastAPI backend,
providing high-level functions for resume analysis, job analysis,
skill matching, career scoring, roadmap generation, and interview practice.
"""

import io
from pathlib import Path
from typing import Optional
from fastapi import Depends
from sqlalchemy.orm import Session
from backend.app.database import get_db

# Import AI module components
from backend.app.ai.integration import (
    extract_resume_information,
    analyze_job_description,
    match_resume_to_job,
    calculate_career_readiness,
    generate_learning_roadmap,
    generate_interview_questions,
    evaluate_interview_answer,
)
from backend.app.ai.schemas.ai_schemas import (
    ResumeExtractionResponse,
    JobAnalysisResponse,
)
from backend.app.ai.schemas.skill_match_schemas import SkillMatchResponse
from backend.app.ai.schemas.career_score_schemas import CareerScoreResponse
from backend.app.ai.schemas.day6_schemas import (
    LearningRoadmapRequest,
    LearningRoadmapResponse,
    InterviewQuestionsRequest,
    InterviewQuestionsResponse,
    InterviewEvaluationRequest,
    InterviewEvaluationResponse,
)
from backend.app.ai.services.roadmap_generator import (
    generate_learning_roadmap as _generate_roadmap_from_request,
)
from backend.app.ai.services.interview_service import (
    generate_interview_questions as _generate_interview_questions_with_request,
    evaluate_interview_answer as _evaluate_interview_answer_with_request,
)

# Import backend models and schemas
from backend.app import models, schemas
from backend.app.services.file_service import (
    ResumeExtractionError,
    extract_text_from_resume_bytes,
    read_and_extract_resume_text,
    validate_resume_text,
)
from backend.app.services.job_service import get_accessible_job_role


class AIIntegrationService:
    """Service class for integrating AI functionality with the backend."""
    
    def __init__(self, db: Session):
        self.db = db

    def get_resume_text(self, resume_id: int, user_id: int) -> str:
        """Verify ownership and extract plain text from a stored resume."""
        resume = self.db.query(models.Resume).filter(
            models.Resume.resume_id == resume_id,
            models.Resume.user_id == user_id
        ).first()

        if not resume:
            raise ValueError("Resume not found")

        return read_and_extract_resume_text(resume.file_path, resume.file_type)
    
    def _validate_and_extract_resume_from_text(self, raw_text: str) -> ResumeExtractionResponse:
        """Validate plain text and extract structured candidate information."""
        resume_text = validate_resume_text(raw_text)
        extraction = extract_resume_information(resume_text)
        profile_fields = (
            extraction.technical_skills,
            extraction.soft_skills,
            extraction.tools_technologies,
            extraction.education,
            extraction.work_experience,
            extraction.internships,
            extraction.projects,
            extraction.certifications,
        )
        if not any(profile_fields):
            raise ResumeExtractionError(
                "We could not identify candidate profile information in this document. Upload a resume with education, skills, projects, certifications, or experience."
            )
        return extraction

    def analyze_resume(self, resume_id: int, user_id: int) -> ResumeExtractionResponse:
        """Extract and validate structured candidate information from a resume."""
        return self._validate_and_extract_resume_from_text(self.get_resume_text(resume_id, user_id))
    
    def analyze_job_description(self, job_id: int, user_id: int) -> JobAnalysisResponse:
        """Analyze a job description and extract structured requirements."""
        job = get_accessible_job_role(self.db, job_id, user_id)

        if not job:
            raise ValueError("Job role not found")
        if not (job.job_title or "").strip() or not (job.job_description or "").strip():
            raise ResumeExtractionError("The selected job role is incomplete. Select a role with a title and description.")

        job_parts = [f"Job Title: {job.job_title}"]
        if job.company:
            job_parts.append(f"Company: {job.company}")
        job_parts.append(f"Job Description:\n{job.job_description}")
        if not (job.required_skills or "").strip() and len(job.job_description.split()) < 8:
            raise ResumeExtractionError("The selected job role does not provide enough requirements to evaluate a resume.")
        if job.required_skills:
            job_parts.append(f"Required Skills: {job.required_skills}")
        job_text = "\n\n".join(job_parts)
        return analyze_job_description(job_text)

    def match_resume_to_job(
        self,
        resume_id: int,
        job_id: int,
        user_id: int
    ) -> SkillMatchResponse:
        """Match a resume against a job description."""
        resume_analysis = self.analyze_resume(resume_id, user_id)
        job_analysis = self.analyze_job_description(job_id, user_id)
        return match_resume_to_job(resume_analysis, job_analysis)

    def calculate_career_readiness(
        self,
        resume_id: int,
        job_id: int,
        user_id: int
    ) -> CareerScoreResponse:
        """Calculate career readiness score."""
        resume_analysis = self.analyze_resume(resume_id, user_id)
        job_analysis = self.analyze_job_description(job_id, user_id)
        match_data = match_resume_to_job(resume_analysis, job_analysis)
        return calculate_career_readiness(resume_analysis, job_analysis, match_data)

    def run_full_analysis_from_text(
        self,
        resume_text: str,
        job_id: int,
        user_id: int,
    ) -> dict:
        """Run extraction, job analysis, skill matching, and career readiness directly from extracted text."""
        resume_analysis = self._validate_and_extract_resume_from_text(resume_text)
        job_analysis = self.analyze_job_description(job_id, user_id)
        skill_match = match_resume_to_job(resume_analysis, job_analysis)
        career_score = calculate_career_readiness(resume_analysis, job_analysis, skill_match)
        return {
            "resume_data": resume_analysis,
            "job_data": job_analysis,
            "skill_match": skill_match,
            "career_score": career_score,
        }

    def run_full_analysis(
        self,
        resume_id: int,
        job_id: int,
        user_id: int,
    ) -> dict:
        """Run resume extraction, job analysis, skill matching, and career readiness in one pass."""
        resume_analysis = self.analyze_resume(resume_id, user_id)
        job_analysis = self.analyze_job_description(job_id, user_id)
        skill_match = match_resume_to_job(resume_analysis, job_analysis)
        career_score = calculate_career_readiness(resume_analysis, job_analysis, skill_match)
        return {
            "resume_data": resume_analysis,
            "job_data": job_analysis,
            "skill_match": skill_match,
            "career_score": career_score,
        }
    
    def generate_learning_roadmap(
        self,
        resume_id: int,
        job_id: int,
        user_id: int
    ) -> LearningRoadmapResponse:
        """Generate a learning roadmap based on persisted skill gaps when available, else run full match."""
        resume = self.db.query(models.Resume).filter(
            models.Resume.resume_id == resume_id,
            models.Resume.user_id == user_id,
        ).first()
        if not resume:
            raise ValueError("Resume not found")
        job = get_accessible_job_role(self.db, job_id, user_id)
        if not job:
            raise ValueError("Job role not found")

        existing_analysis = (
            self.db.query(models.ResumeAnalysis)
            .filter(
                models.ResumeAnalysis.resume_id == resume_id,
                models.ResumeAnalysis.job_id == job_id,
            )
            .order_by(models.ResumeAnalysis.analysis_id.desc())
            .first()
        )
        if existing_analysis:
            gaps = (
                self.db.query(models.SkillGap)
                .filter(models.SkillGap.analysis_id == existing_analysis.analysis_id)
                .order_by(models.SkillGap.gap_id.asc())
                .all()
            )
            if gaps:
                missing_skills = [g.skill_name for g in gaps if g.status == "missing"]
                partial_skills = [g.skill_name for g in gaps if g.status == "partial"]
                if not missing_skills and not partial_skills:
                    # Strengthen matched skills if candidate already satisfies all detected gaps
                    partial_skills = [g.skill_name for g in gaps[:4]]
                request = LearningRoadmapRequest(
                    missing_skills=missing_skills,
                    partially_matched_skills=partial_skills,
                    job_title=job.job_title,
                )
                return _generate_roadmap_from_request(request)

        resume_analysis = self.analyze_resume(resume_id, user_id)
        job_analysis = self.analyze_job_description(job_id, user_id)
        skill_match = match_resume_to_job(resume_analysis, job_analysis)

        # Use AI module to generate roadmap
        return generate_learning_roadmap(skill_match, job_analysis)
    
    def generate_interview_questions(
        self,
        job_id: int,
        user_id: int,
        num_questions: int = 5,
        categories: Optional[list[str]] = None,
        difficulty_mix: Optional[dict] = None,
        resume_id: Optional[int] = None,
    ) -> InterviewQuestionsResponse:
        """Generate interview questions for a job role, enriched with candidate skill gaps when available."""
        job = get_accessible_job_role(self.db, job_id, user_id)
        if not job:
            raise ValueError("Job role not found")

        job_analysis = self.analyze_job_description(job_id, user_id)

        candidate_skills: list[str] = []
        missing_skills: list[str] = []

        analysis_query = (
            self.db.query(models.ResumeAnalysis)
            .join(models.Resume, models.Resume.resume_id == models.ResumeAnalysis.resume_id)
            .filter(
                models.Resume.user_id == user_id,
                models.ResumeAnalysis.job_id == job_id,
            )
        )
        if resume_id is not None:
            analysis_query = analysis_query.filter(models.ResumeAnalysis.resume_id == resume_id)
        latest_analysis = analysis_query.order_by(models.ResumeAnalysis.analysis_id.desc()).first()

        if latest_analysis:
            gaps = (
                self.db.query(models.SkillGap)
                .filter(models.SkillGap.analysis_id == latest_analysis.analysis_id)
                .all()
            )
            candidate_skills = [g.skill_name for g in gaps if g.status == "matched"]
            missing_skills = [g.skill_name for g in gaps if g.status in ("missing", "partial")]

        allowed_categories = ["Technical", "Behavioral", "Situational"]
        selected_categories = [c for c in (categories or allowed_categories) if c in allowed_categories]
        if not selected_categories:
            selected_categories = allowed_categories

        request = InterviewQuestionsRequest(
            job_title=job_analysis.job_title or job.job_title,
            job_description=job.job_description,
            candidate_skills=candidate_skills,
            missing_skills=missing_skills,
            num_questions=num_questions,
            categories=selected_categories,
            difficulty_mix=difficulty_mix,
        )
        return _generate_interview_questions_with_request(request)

    def evaluate_interview_answer(
        self,
        question: str,
        answer: str,
        job_title: str,
        expected_points: Optional[list[str]] = None,
        category: str = "Technical",
    ) -> InterviewEvaluationResponse:
        """Evaluate an interview answer using the AI evaluation service."""
        valid_category = category if category in ("Technical", "Behavioral", "Situational") else "Technical"
        request = InterviewEvaluationRequest(
            question=question,
            candidate_answer=answer,
            job_title=job_title or "Target Role",
            expected_answer_points=expected_points or [],
            category=valid_category,
        )
        return _evaluate_interview_answer_with_request(request)
    
    def _extract_text_from_file(self, file_content: bytes, file_type: Optional[str]) -> str:
        """Extract text from PDF or DOCX file."""
        return extract_text_from_resume_bytes(file_content, file_type)


def get_ai_service(db: Session = Depends(get_db)) -> AIIntegrationService:
    """Dependency injection for AI service with an injected database session."""
    return AIIntegrationService(db)