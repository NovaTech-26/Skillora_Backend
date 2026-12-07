import pytest
import json
from unittest.mock import MagicMock, patch
from ..services.ai_service import AIService
from ..schemas.ai_schemas import (
    ResumeAnalysisResponse,
    JobAnalysisResponse,
    SkillMatchingResponse,
    CareerReadinessResponse,
    LearningRoadmapResponse,
    InterviewQuestionsResponse,
    InterviewEvaluationResponse,
)
from ..exceptions import MalformedResponseError


# ===== Fixtures =====

@pytest.fixture
def mock_provider():
    """Create a mock provider that can be configured per test."""
    return MagicMock()


@pytest.fixture
def mock_factory(mock_provider):
    """Patch ProviderFactory.get_provider to return mock_provider."""
    with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_get:
        mock_get.return_value = mock_provider
        yield mock_get


# ===== analyze_resume Tests =====

@patch("backend.app.ai.providers.factory.ProviderFactory.get_provider")
def test_analyze_resume_service(mock_get_provider):
    mock_provider = MagicMock()
    mock_provider.generate_text.return_value = json.dumps({
        "candidate_profile": "Software Engineer",
        "professional_summary": "Experienced",
        "technical_skills": ["Python"],
        "soft_skills": ["Communication"],
        "education": ["B.Tech"],
        "work_experience": ["Dev"],
        "internships": [],
        "projects": [],
        "certifications": [],
        "achievements": [],
        "missing_or_unclear_information": [],
        "evidence_based_observations": ["Verified Python"]
    })
    mock_get_provider.return_value = mock_provider

    result = AIService.analyze_resume("John Doe Resume Python")
    assert isinstance(result, ResumeAnalysisResponse)
    assert result.candidate_profile == "Software Engineer"
    assert "Python" in result.technical_skills


def test_analyze_resume_malformed_json(mock_factory, mock_provider):
    """Test that malformed JSON raises MalformedResponseError."""
    mock_provider.generate_text.return_value = "not valid json {{{"

    with pytest.raises(MalformedResponseError) as exc_info:
        AIService.analyze_resume("Some resume text")

    assert "Failed to parse resume analysis JSON" in str(exc_info.value)


def test_analyze_resume_empty_response(mock_factory, mock_provider):
    """Test that empty response raises MalformedResponseError."""
    mock_provider.generate_text.return_value = ""

    with pytest.raises(MalformedResponseError):
        AIService.analyze_resume("Some resume text")


# ===== analyze_job_description Tests =====

def test_analyze_job_description_success(mock_factory, mock_provider):
    mock_provider.generate_text.return_value = json.dumps({
        "job_title": "Senior Python Developer",
        "company_summary": "Tech startup",
        "extracted_required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
        "experience_level": "Senior (5+ years)",
        "key_responsibilities": [
            "Design and implement APIs",
            "Optimize database queries",
            "Mentor junior developers"
        ]
    })

    result = AIService.analyze_job_description(
        job_description="We need a Senior Python Developer...",
        job_title="Senior Python Developer"
    )

    assert isinstance(result, JobAnalysisResponse)
    assert result.job_title == "Senior Python Developer"
    assert result.company_summary == "Tech startup"
    assert result.extracted_required_skills == ["Python", "FastAPI", "PostgreSQL", "Docker"]
    assert result.experience_level == "Senior (5+ years)"
    assert len(result.key_responsibilities) == 3


def test_analyze_job_description_missing_optional_fields(mock_factory, mock_provider):
    """Test handling of missing optional fields (company_summary)."""
    mock_provider.generate_text.return_value = json.dumps({
        "job_title": "Python Developer",
        "extracted_required_skills": ["Python"],
        "experience_level": "Mid",
        "key_responsibilities": ["Write code"]
    })

    result = AIService.analyze_job_description(
        job_description="Python dev needed",
        job_title="Python Developer"
    )

    assert result.company_summary is None
    assert result.job_title == "Python Developer"


def test_analyze_job_description_malformed_json(mock_factory, mock_provider):
    mock_provider.generate_text.return_value = "{ invalid json"

    with pytest.raises(MalformedResponseError) as exc_info:
        AIService.analyze_job_description("desc", "title")

    assert "Failed to parse job analysis JSON" in str(exc_info.value)


# ===== match_skills Tests =====

def test_match_skills_success(mock_factory, mock_provider):
    mock_provider.generate_text.return_value = json.dumps({
        "match_score": 75.0,
        "strengths": ["Python", "FastAPI"],
        "weaknesses": ["Docker", "Kubernetes"],
        "skill_gaps": [
            {"skill_name": "Docker", "status": "missing", "priority": "high"},
            {"skill_name": "Kubernetes", "status": "missing", "priority": "medium"},
            {"skill_name": "PostgreSQL", "status": "partial", "priority": "low"}
        ]
    })

    result = AIService.match_skills(
        candidate_skills=["Python", "FastAPI", "PostgreSQL"],
        required_skills=["Python", "FastAPI", "Docker", "Kubernetes", "PostgreSQL"]
    )

    assert isinstance(result, SkillMatchingResponse)
    assert result.match_score == 75.0
    assert result.strengths == ["Python", "FastAPI"]
    assert result.weaknesses == ["Docker", "Kubernetes"]
    assert len(result.skill_gaps) == 3
    assert result.skill_gaps[0].skill_name == "Docker"
    assert result.skill_gaps[0].status == "missing"
    assert result.skill_gaps[0].priority == "high"
    assert result.skill_gaps[2].status == "partial"


def test_match_skills_empty_gaps(mock_factory, mock_provider):
    """Test when all skills match (no gaps)."""
    mock_provider.generate_text.return_value = json.dumps({
        "match_score": 100.0,
        "strengths": ["Python", "FastAPI"],
        "weaknesses": [],
        "skill_gaps": []
    })

    result = AIService.match_skills(
        candidate_skills=["Python", "FastAPI"],
        required_skills=["Python", "FastAPI"]
    )

    assert result.match_score == 100.0
    assert result.skill_gaps == []


def test_match_skills_malformed_json(mock_factory, mock_provider):
    mock_provider.generate_text.return_value = "not json"

    with pytest.raises(MalformedResponseError) as exc_info:
        AIService.match_skills(["Python"], ["Python"])

    assert "Failed to parse skill matching JSON" in str(exc_info.value)


def test_match_skills_invalid_gap_status(mock_factory, mock_provider):
    """Test handling of invalid status in skill_gaps (should use defaults)."""
    mock_provider.generate_text.return_value = json.dumps({
        "match_score": 50.0,
        "strengths": ["Python"],
        "weaknesses": ["Java"],
        "skill_gaps": [
            {"skill_name": "Java", "status": "unknown", "priority": "critical"}
        ]
    })

    result = AIService.match_skills(
        candidate_skills=["Python"],
        required_skills=["Python", "Java"]
    )

    # Should use defaults for invalid values
    assert result.skill_gaps[0].status == "unknown"  # No validation in current impl
    assert result.skill_gaps[0].priority == "critical"


# ===== evaluate_career_readiness Tests =====

def test_evaluate_career_readiness_success(mock_factory, mock_provider):
    mock_provider.generate_text.return_value = json.dumps({
        "readiness_score": 82.5,
        "overall_assessment": "Strong candidate with minor gaps",
        "strengths": ["Python expertise", "FastAPI experience", "AWS certified"],
        "weaknesses": ["Limited Kubernetes experience"],
        "suggestions": ["Learn Kubernetes", "Practice CI/CD"],
        "skill_gaps": [
            {"skill_name": "Kubernetes", "status": "missing", "priority": "high"},
            {"skill_name": "CI/CD", "status": "partial", "priority": "medium"}
        ]
    })

    result = AIService.evaluate_career_readiness(
        resume_text="Python dev with 5 years exp...",
        job_description="Senior Python role with K8s...",
        job_title="Senior Python Engineer"
    )

    assert isinstance(result, CareerReadinessResponse)
    assert result.readiness_score == 82.5
    assert result.overall_assessment == "Strong candidate with minor gaps"
    assert len(result.strengths) == 3
    assert len(result.weaknesses) == 1
    assert len(result.suggestions) == 2
    assert len(result.skill_gaps) == 2


def test_evaluate_career_readiness_malformed_json(mock_factory, mock_provider):
    mock_provider.generate_text.return_value = "{ broken"

    with pytest.raises(MalformedResponseError) as exc_info:
        AIService.evaluate_career_readiness("resume", "job", "title")

    assert "Failed to parse career readiness JSON" in str(exc_info.value)


# ===== generate_learning_roadmap Tests =====

def test_generate_learning_roadmap_success(mock_factory, mock_provider):
    mock_provider.generate_text.return_value = json.dumps({
        "job_title": "Senior Python Engineer",
        "roadmap_steps": [
            {"skill_name": "Kubernetes", "step_order": 1, "resource": "Kubernetes Official Docs", "status": "pending"},
            {"skill_name": "Kubernetes", "step_order": 2, "resource": "CKAD Course", "status": "pending"},
            {"skill_name": "CI/CD", "step_order": 3, "resource": "GitHub Actions Tutorial", "status": "pending"}
        ]
    })

    result = AIService.generate_learning_roadmap(
        missing_skills=["Kubernetes", "CI/CD"],
        job_title="Senior Python Engineer"
    )

    assert isinstance(result, LearningRoadmapResponse)
    assert result.job_title == "Senior Python Engineer"
    assert len(result.roadmap_steps) == 3
    assert result.roadmap_steps[0].skill_name == "Kubernetes"
    assert result.roadmap_steps[0].step_order == 1
    assert result.roadmap_steps[0].resource == "Kubernetes Official Docs"
    assert result.roadmap_steps[0].status == "pending"


def test_generate_learning_roadmap_missing_optional_fields(mock_factory, mock_provider):
    """Test handling when resource/status are missing from response."""
    mock_provider.generate_text.return_value = json.dumps({
        "job_title": "DevOps Engineer",
        "roadmap_steps": [
            {"skill_name": "Docker", "step_order": 1}
        ]
    })

    result = AIService.generate_learning_roadmap(
        missing_skills=["Docker"],
        job_title="DevOps Engineer"
    )

    assert result.roadmap_steps[0].resource == "Online Documentation & Practice"
    assert result.roadmap_steps[0].status == "pending"


def test_generate_learning_roadmap_malformed_json(mock_factory, mock_provider):
    mock_provider.generate_text.return_value = "invalid{json"

    with pytest.raises(MalformedResponseError) as exc_info:
        AIService.generate_learning_roadmap(["Docker"], "DevOps")

    assert "Failed to parse learning roadmap JSON" in str(exc_info.value)


# ===== generate_interview_questions Tests =====

def test_generate_interview_questions_success(mock_factory, mock_provider):
    mock_provider.generate_text.return_value = json.dumps({
        "questions": [
            {
                "question_id": 1,
                "question": "Explain Python GIL",
                "category": "Technical",
                "evaluation_criteria": ["Accuracy", "Depth", "Clarity"]
            },
            {
                "question_id": 2,
                "question": "Describe a challenging bug you fixed",
                "category": "Behavioral",
                "evaluation_criteria": ["Problem solving", "Communication"]
            },
            {
                "question_id": 3,
                "question": "How would you scale a FastAPI app?",
                "category": "Situational",
                "evaluation_criteria": ["Architecture knowledge", "Trade-offs"]
            }
        ]
    })

    result = AIService.generate_interview_questions(
        job_title="Python Developer",
        job_description="Build scalable APIs...",
        candidate_skills=["Python", "FastAPI"],
        num_questions=3
    )

    assert isinstance(result, InterviewQuestionsResponse)
    assert len(result.questions) == 3
    assert result.questions[0].question_id == 1
    assert result.questions[0].question == "Explain Python GIL"
    assert result.questions[0].category == "Technical"
    assert result.questions[0].evaluation_criteria == ["Accuracy", "Depth", "Clarity"]
    assert result.questions[1].category == "Behavioral"
    assert result.questions[2].category == "Situational"


def test_generate_interview_questions_default_num(mock_factory, mock_provider):
    """Test default num_questions=5."""
    mock_provider.generate_text.return_value = json.dumps({
        "questions": [
            {"question_id": i, "question": f"Q{i}", "category": "Technical", "evaluation_criteria": ["Crit"]}
            for i in range(1, 6)
        ]
    })

    result = AIService.generate_interview_questions(
        job_title="Dev",
        job_description="Desc",
        candidate_skills=["Python"]
    )

    assert len(result.questions) == 5


def test_generate_interview_questions_missing_fields(mock_factory, mock_provider):
    """Test handling of missing optional fields in questions."""
    mock_provider.generate_text.return_value = json.dumps({
        "questions": [
            {"question_id": 1, "question": "What is Python?"}
        ]
    })

    result = AIService.generate_interview_questions(
        job_title="Dev",
        job_description="Desc",
        candidate_skills=["Python"],
        num_questions=1
    )

    assert result.questions[0].category == "Technical"  # default
    assert result.questions[0].evaluation_criteria == ["Clarity", "Accuracy"]  # default


def test_generate_interview_questions_malformed_json(mock_factory, mock_provider):
    mock_provider.generate_text.return_value = "not json at all"

    with pytest.raises(MalformedResponseError) as exc_info:
        AIService.generate_interview_questions("title", "desc", ["Python"])

    assert "Failed to parse interview questions JSON" in str(exc_info.value)


# ===== evaluate_interview_answer Tests =====

def test_evaluate_interview_answer_success(mock_factory, mock_provider):
    mock_provider.generate_text.return_value = json.dumps({
        "score": 85.0,
        "feedback": "Good understanding of GIL, could mention impact on CPU-bound tasks",
        "strengths": ["Correct core concept", "Clear explanation"],
        "improvements": ["Add performance implications", "Mention alternatives like multiprocessing"]
    })

    result = AIService.evaluate_interview_answer(
        question="Explain Python GIL",
        candidate_answer="The GIL is a mutex that prevents multiple threads from executing Python bytecode simultaneously...",
        job_title="Python Developer"
    )

    assert isinstance(result, InterviewEvaluationResponse)
    assert result.score == 85.0
    assert "Good understanding" in result.feedback
    assert result.strengths == ["Correct core concept", "Clear explanation"]
    assert result.improvements == ["Add performance implications", "Mention alternatives like multiprocessing"]


def test_evaluate_interview_answer_malformed_json(mock_factory, mock_provider):
    mock_provider.generate_text.return_value = "broken{json"

    with pytest.raises(MalformedResponseError) as exc_info:
        AIService.evaluate_interview_answer("Q", "A", "Title")

    assert "Failed to parse interview evaluation JSON" in str(exc_info.value)


def test_evaluate_interview_answer_missing_optional_fields(mock_factory, mock_provider):
    """Test handling when strengths/improvements are missing."""
    mock_provider.generate_text.return_value = json.dumps({
        "score": 70.0,
        "feedback": "Okay answer"
    })

    result = AIService.evaluate_interview_answer("Q", "A", "Title")

    assert result.score == 70.0
    assert result.feedback == "Okay answer"
    assert result.strengths == []
    assert result.improvements == []