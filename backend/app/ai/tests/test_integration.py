"""Tests for Skillora Day 7 Integration Functions.

Tests the seven public integration functions for input validation, output models,
correct delegation to existing services, and error handling.
Mock cloud providers; no real API calls.
"""

import pytest
from unittest.mock import patch, MagicMock
import json

from .. import (
    extract_resume_information,
    analyze_job_description,
    match_resume_to_job,
    calculate_career_readiness,
    generate_learning_roadmap,
    generate_interview_questions,
    evaluate_interview_answer,
)
from ..schemas.ai_schemas import ResumeExtractionResponse, JobAnalysisResponse
from ..schemas.skill_match_schemas import SkillMatchResponse, SkillMatchItem, SkillMatchSummary
from ..schemas.career_score_schemas import CareerScoreResponse
from ..schemas.day6_schemas import LearningRoadmapResponse, InterviewQuestionsResponse, InterviewEvaluationResponse


class TestExtractResumeInformation:
    """Tests for extract_resume_information integration function."""

    @pytest.fixture
    def mock_extraction_response(self):
        return {
            "technical_skills": [
                {"skill_name": "Python", "evidence": "Python (5 years)", "category": "technical"},
                {"skill_name": "FastAPI", "evidence": "FastAPI (3 years)", "category": "technical"},
            ],
            "soft_skills": [
                {"skill_name": "Communication", "evidence": "Team leadership", "category": "soft"},
            ],
            "tools_technologies": [],
            "education": [
                {"degree": "B.Tech in Computer Science", "institution": "IIT Delhi", "graduation_year": 2018, "details": None}
            ],
            "work_experience": [
                {"title": "Senior Software Engineer", "company": "TechCorp", "start_date": "2021-01", "end_date": "Present", "is_internship": False, "description": "Led team", "technologies": ["Python"]}
            ],
            "internships": [],
            "projects": [],
            "certifications": [],
            "missing_information": [],
            "extraction_notes": "Success"
        }

    def test_extract_resume_information_returns_valid_response(self, mock_extraction_response):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.return_value = json.dumps(mock_extraction_response)
            mock_factory.return_value = mock_provider

            result = extract_resume_information("Sample resume text")

        assert isinstance(result, ResumeExtractionResponse)
        assert len(result.technical_skills) == 2
        assert result.technical_skills[0].skill_name == "Python"
        assert result.technical_skills[0].evidence == "Python (5 years)"
        assert result.education[0].degree == "B.Tech in Computer Science"

    def test_extract_resume_information_empty_input_raises(self):
        with pytest.raises(Exception):
            extract_resume_information("")

    def test_extract_resume_information_malformed_response_raises(self):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.return_value = "not valid json"
            mock_factory.return_value = mock_provider

            with pytest.raises(Exception):
                extract_resume_information("Sample text")


class TestAnalyzeJobDescription:
    """Tests for analyze_job_description integration function."""

    @pytest.fixture
    def mock_job_analysis_response(self):
        return {
            "job_title": "Senior Backend Engineer",
            "company_summary": "Tech company",
            "extracted_required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "experience_level": "5+ years",
            "key_responsibilities": ["Design APIs", "Optimize DB"]
        }

    def test_analyze_job_description_returns_valid_response(self, mock_job_analysis_response):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.return_value = json.dumps(mock_job_analysis_response)
            mock_factory.return_value = mock_provider

            result = analyze_job_description("Job description text")

        assert isinstance(result, JobAnalysisResponse)
        assert result.job_title == "Senior Backend Engineer"
        assert result.extracted_required_skills == ["Python", "FastAPI", "PostgreSQL"]
        assert result.experience_level == "5+ years"

    def test_analyze_job_description_empty_input_raises(self):
        with pytest.raises(Exception):
            analyze_job_description("")


class TestMatchResumeToJob:
    """Tests for match_resume_to_job integration function."""

    @pytest.fixture
    def sample_resume(self):
        return ResumeExtractionResponse(
            technical_skills=[
                {"skill_name": "Python", "evidence": "Python (5 years)", "category": "technical"},
                {"skill_name": "FastAPI", "evidence": "FastAPI (3 years)", "category": "technical"},
                {"skill_name": "Docker", "evidence": "Docker (3 years)", "category": "tool"},
            ],
            soft_skills=[],
            tools_technologies=[],
            education=[],
            work_experience=[],
            internships=[],
            projects=[],
            certifications=[],
            missing_information=[],
        )

    @pytest.fixture
    def sample_job(self):
        return JobAnalysisResponse(
            job_title="Senior Python Developer",
            company_summary="AI platform",
            extracted_required_skills=["Python", "Docker"],
            experience_level="5+ years",
            key_responsibilities=["Build APIs"],
            required_technical_skills=[
                {"skill_name": "Python", "evidence": "Python req", "is_required": True, "category": "technical"},
                {"skill_name": "FastAPI", "evidence": "FastAPI req", "is_required": True, "category": "technical"},
                {"skill_name": "Docker", "evidence": "Docker req", "is_required": True, "category": "tool"},
                {"skill_name": "Kubernetes", "evidence": "K8s req", "is_required": True, "category": "tool"},
            ],
            preferred_technical_skills=[
                {"skill_name": "GraphQL", "evidence": "GraphQL pref", "is_required": False, "category": "technical"},
            ],
            soft_skills=[],
            education_requirements=[],
            experience_requirements=[],
            responsibilities=[],
            tools_technologies=[],
            important_qualifications=[],
            missing_information=[],
        )

    def test_match_resume_to_job_returns_valid_response(self, sample_resume, sample_job):
        result = match_resume_to_job(sample_resume, sample_job)

        assert isinstance(result, SkillMatchResponse)
        assert 0 <= result.match_score <= 100
        assert len(result.skill_evaluations) > 0
        assert result.summary.total_job_skills > 0
        assert isinstance(result.strengths, list)
        assert isinstance(result.weaknesses, list)
        assert isinstance(result.recommendations, list)

    def test_match_resume_to_job_preserves_priority_and_required(self, sample_resume, sample_job):
        result = match_resume_to_job(sample_resume, sample_job)

        for eval_item in result.skill_evaluations:
            assert eval_item.priority in ("high", "medium", "low")
            assert isinstance(eval_item.is_required, bool)
            assert eval_item.status in ("matched", "missing", "partial")


class TestCalculateCareerReadiness:
    """Tests for calculate_career_readiness integration function."""

    @pytest.fixture
    def sample_resume(self):
        return ResumeExtractionResponse(
            technical_skills=[
                {"skill_name": "Python", "evidence": "Python exp", "category": "technical"},
                {"skill_name": "FastAPI", "evidence": "FastAPI exp", "category": "technical"},
            ],
            soft_skills=[{"skill_name": "Communication", "evidence": "Comm exp", "category": "soft"}],
            tools_technologies=[{"skill_name": "Docker", "evidence": "Docker exp", "category": "tool"}],
            education=[{"degree": "B.Tech in CS", "institution": "IIT", "graduation_year": 2018}],
            work_experience=[
                {"title": "SE", "company": "A", "start_date": "2020-01", "end_date": "Present", "is_internship": False}
            ],
            internships=[],
            projects=[],
            certifications=[{"name": "AWS Cert", "issuer": "AWS", "date_obtained": "2022"}],
            missing_information=[],
        )

    @pytest.fixture
    def sample_job(self):
        return JobAnalysisResponse(
            job_title="Senior Python Developer",
            company_summary="AI platform",
            extracted_required_skills=["Python"],
            experience_level="5+ years",
            key_responsibilities=["Build APIs"],
            required_technical_skills=[
                {"skill_name": "Python", "evidence": "req", "is_required": True, "category": "technical"},
                {"skill_name": "FastAPI", "evidence": "req", "is_required": True, "category": "technical"},
            ],
            preferred_technical_skills=[],
            soft_skills=[
                {"skill_name": "Communication", "evidence": "req", "is_required": True, "category": "soft"},
            ],
            education_requirements=[
                {"degree": "Bachelor's in CS", "is_required": True, "field_of_study": "CS", "evidence": "req"}
            ],
            experience_requirements=[
                {"years_required": 3, "is_required": True, "description": "3+ years", "evidence": "req"}
            ],
            responsibilities=[],
            tools_technologies=[
                {"skill_name": "Docker", "evidence": "req", "is_required": True, "category": "tool"},
            ],
            important_qualifications=[
                {"name": "AWS Cert", "is_required": False, "evidence": "pref"}
            ],
            missing_information=[],
        )

    @pytest.fixture
    def sample_match(self, sample_job):
        from ..schemas.skill_match_schemas import SkillMatchItem, SkillMatchSummary
        return SkillMatchResponse(
            match_score=80.0,
            skill_evaluations=[
                SkillMatchItem(skill_name="Python", status="matched", priority="high", evidence="Python exp", explanation="", is_required=True, category="technical"),
                SkillMatchItem(skill_name="FastAPI", status="matched", priority="high", evidence="FastAPI exp", explanation="", is_required=True, category="technical"),
                SkillMatchItem(skill_name="Communication", status="matched", priority="high", evidence="Comm exp", explanation="", is_required=True, category="soft"),
                SkillMatchItem(skill_name="Docker", status="matched", priority="high", evidence="Docker exp", explanation="", is_required=True, category="tool"),
            ],
            summary=SkillMatchSummary(
                total_job_skills=4,
                matched_skills=4,
                partially_matched_skills=0,
                missing_skills=0,
                required_skills_matched=4,
                required_skills_missing=0,
                preferred_skills_matched=0,
                preferred_skills_missing=0,
            ),
            strengths=["Python", "FastAPI", "Communication", "Docker"],
            weaknesses=[],
            recommendations=[],
        )

    def test_calculate_career_readiness_returns_valid_response(self, sample_resume, sample_job, sample_match):
        result = calculate_career_readiness(sample_resume, sample_job, sample_match)

        assert isinstance(result, CareerScoreResponse)
        assert 0.0 <= result.overall_score <= 100.0
        assert 0.0 <= result.technical_skill_score <= 100.0
        assert 0.0 <= result.qualification_score <= 100.0
        assert 0.0 <= result.experience_score <= 100.0
        assert len(result.components) == 4
        assert result.disclaimer is not None
        assert "does not guarantee employment" in result.disclaimer.lower()
        assert result.evaluation_method is not None

    def test_calculate_career_readiness_component_weights(self, sample_resume, sample_job, sample_match):
        result = calculate_career_readiness(sample_resume, sample_job, sample_match)

        weights = {c.name: c.weight for c in result.components}
        assert weights["Technical Skills"] == 0.40
        assert weights["Experience"] == 0.30
        assert weights["Qualifications"] == 0.20
        assert weights["Soft Skills"] == 0.10


class TestGenerateLearningRoadmap:
    """Tests for generate_learning_roadmap integration function."""

    @pytest.fixture
    def sample_job(self):
        return JobAnalysisResponse(
            job_title="Senior Backend Engineer",
            company_summary="Tech company",
            extracted_required_skills=[],
            experience_level="5+ years",
            key_responsibilities=[],
        )

    @pytest.fixture
    def sample_match(self):
        from ..schemas.skill_match_schemas import SkillMatchItem, SkillMatchSummary
        return SkillMatchResponse(
            match_score=50.0,
            skill_evaluations=[
                SkillMatchItem(skill_name="Kubernetes", status="missing", priority="high", evidence=None, explanation="", is_required=True, category="tool"),
                SkillMatchItem(skill_name="GraphQL", status="missing", priority="medium", evidence=None, explanation="", is_required=False, category="technical"),
                SkillMatchItem(skill_name="Docker", status="partial", priority="high", evidence="Docker exp", explanation="", is_required=True, category="tool"),
            ],
            summary=SkillMatchSummary(
                total_job_skills=3,
                matched_skills=0,
                partially_matched_skills=1,
                missing_skills=2,
                required_skills_matched=0,
                required_skills_missing=2,
                preferred_skills_matched=0,
                preferred_skills_missing=1,
            ),
            strengths=[],
            weaknesses=["Kubernetes", "GraphQL"],
            recommendations=[],
        )

    def test_generate_learning_roadmap_returns_valid_response(self, sample_match, sample_job):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.return_value = json.dumps({
                "roadmap_steps": [
                    {
                        "skill_name": "Kubernetes",
                        "step_order": 1,
                        "learning_objective": "Learn K8s basics",
                        "estimated_duration_hours": 4.0,
                        "resources": [
                            {"title": "K8s Docs", "url": "https://k8s.io", "resource_type": "documentation", "is_free": True}
                        ],
                        "status": "pending",
                        "prerequisites": ["Docker"]
                    }
                ]
            })
            mock_factory.return_value = mock_provider

            result = generate_learning_roadmap(sample_match, sample_job)

        assert isinstance(result, LearningRoadmapResponse)
        assert result.job_title == "Senior Backend Engineer"
        assert result.total_skills >= 1
        assert result.total_steps >= 1
        assert result.estimated_total_hours > 0
        assert len(result.roadmap_steps) >= 1
        assert result.disclaimer is not None

    def test_generate_learning_roadmap_extracts_missing_and_partial(self, sample_match, sample_job):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            # Mock LLM to return roadmap steps for the missing/partial skills
            mock_provider.generate_text.return_value = json.dumps({
                "roadmap_steps": [
                    {
                        "skill_name": "Kubernetes",
                        "step_order": 1,
                        "learning_objective": "Learn K8s basics",
                        "estimated_duration_hours": 4.0,
                        "resources": [
                            {"title": "K8s Docs", "url": "https://k8s.io", "resource_type": "documentation", "is_free": True}
                        ],
                        "status": "pending",
                        "prerequisites": ["Docker"]
                    },
                    {
                        "skill_name": "GraphQL",
                        "step_order": 1,
                        "learning_objective": "Learn GraphQL basics",
                        "estimated_duration_hours": 3.0,
                        "resources": [
                            {"title": "GraphQL Docs", "url": "https://graphql.org", "resource_type": "documentation", "is_free": True}
                        ],
                        "status": "pending",
                        "prerequisites": []
                    }
                ]
            })
            mock_factory.return_value = mock_provider

            result = generate_learning_roadmap(sample_match, sample_job)

        assert result.total_skills >= 1
        # Verify missing and partial skills are included
        skill_names = {step.skill_name for step in result.roadmap_steps}
        assert "Kubernetes" in skill_names  # missing required
        assert "GraphQL" in skill_names  # missing preferred


class TestGenerateInterviewQuestions:
    """Tests for generate_interview_questions integration function."""

    @pytest.fixture
    def sample_job(self):
        return JobAnalysisResponse(
            job_title="Senior Backend Engineer",
            company_summary="Tech company",
            extracted_required_skills=["Python", "FastAPI"],
            experience_level="5+ years",
            key_responsibilities=["Build APIs"],
            analysis_notes="We need a senior engineer with Python and FastAPI experience."
        )

    def test_generate_interview_questions_returns_valid_response(self, sample_job):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.return_value = json.dumps({
                "questions": [
                    {
                        "question_id": 1,
                        "question": "How would you design a rate limiter?",
                        "category": "Technical",
                        "difficulty": "Hard",
                        "expected_answer_points": ["Token bucket", "Redis", "Distributed"],
                        "skill_tags": ["System Design", "Redis"],
                        "follow_up_hints": ["Multi-region?"]
                    }
                ]
            })
            mock_factory.return_value = mock_provider

            result = generate_interview_questions(sample_job)

        assert isinstance(result, InterviewQuestionsResponse)
        assert result.job_title == "Senior Backend Engineer"
        assert result.total_questions == 1
        assert result.categories_covered == ["Technical"]
        assert len(result.questions) == 1
        assert result.questions[0].question_id == 1
        assert result.questions[0].category == "Technical"
        assert result.questions[0].difficulty == "Hard"
        assert len(result.questions[0].expected_answer_points) == 3
        assert result.disclaimer is not None

    def test_generate_interview_questions_uses_job_data(self, sample_job):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.return_value = json.dumps({"questions": []})
            mock_factory.return_value = mock_provider

            result = generate_interview_questions(sample_job)

        assert result.job_title == sample_job.job_title


class TestEvaluateInterviewAnswer:
    """Tests for evaluate_interview_answer integration function."""

    def test_evaluate_interview_answer_returns_valid_response(self):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.return_value = json.dumps({
                "score": 85.0,
                "feedback": "Good answer",
                "strengths": ["Clear explanation"],
                "missing_concepts": ["Distributed"],
                "improvement_suggestions": ["Study more"]
            })
            mock_factory.return_value = mock_provider

            result = evaluate_interview_answer(
                question="How to design a rate limiter?",
                answer="Use token bucket with Redis",
                expected_points=["Token bucket", "Redis", "Distributed", "Fairness"]
            )

        assert isinstance(result, InterviewEvaluationResponse)
        assert 0.0 <= result.score <= 100.0
        assert result.feedback == "Good answer"
        assert len(result.strengths) == 1
        assert len(result.missing_concepts) == 1
        assert len(result.improvement_suggestions) == 1
        assert result.disclaimer is not None
        assert "AI estimate" in result.disclaimer
        assert "not an objective measure" in result.disclaimer

    def test_evaluate_interview_answer_score_clamped(self):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            # Test max clamp
            mock_provider.generate_text.return_value = json.dumps({
                "score": 150.0,
                "feedback": "Test",
                "strengths": [],
                "missing_concepts": [],
                "improvement_suggestions": []
            })
            mock_factory.return_value = mock_provider

            result = evaluate_interview_answer(
                question="Test?",
                answer="Test",
                expected_points=[]
            )

            assert result.score == 100.0  # Clamped to max

            # Test min clamp
            mock_provider.generate_text.return_value = json.dumps({
                "score": -50.0,
                "feedback": "Test",
                "strengths": [],
                "missing_concepts": [],
                "improvement_suggestions": []
            })

            result = evaluate_interview_answer(
                question="Test?",
                answer="Test",
                expected_points=[]
            )

            assert result.score == 0.0  # Clamped to min


class TestIntegrationErrorHandling:
    """Tests for error handling in integration functions."""

    def test_malformed_response_raises(self):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.return_value = "invalid json{"
            mock_factory.return_value = mock_provider

            with pytest.raises(Exception):
                extract_resume_information("text")

    def test_provider_error_propagates(self):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            from ..exceptions import ProviderError
            mock_factory.side_effect = ProviderError("No API key")

            with pytest.raises(ProviderError):
                extract_resume_information("text")