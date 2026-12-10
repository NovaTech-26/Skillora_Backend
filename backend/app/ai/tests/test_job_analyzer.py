import pytest
import json
import re
from unittest.mock import MagicMock, patch
from ..services.job_analyzer import analyze_job_description, _normalize_ws
from ..schemas.ai_schemas import (
    JobAnalysisResponse, JobDescriptionAnalysisRequest, JobSkillEvidence, JobEducationRequirement,
    JobExperienceRequirement, JobResponsibility, JobQualification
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


# ===== Sample job descriptions =====

SAMPLE_JOB_DESCRIPTION = """
Senior Software Engineer - Backend
TechCorp Inc.

ABOUT THE ROLE
We are looking for a Senior Software Engineer to join our backend team building scalable microservices
for our AI-powered career platform. You will design and implement high-performance APIs, optimize
database performance, and mentor junior engineers.

REQUIRED QUALIFICATIONS
- Bachelor's degree in Computer Science or related field
- 5+ years of professional software development experience
- Expert proficiency in Python (FastAPI, Django) and PostgreSQL
- Strong experience with Docker and Kubernetes
- Proven track record of building RESTful APIs and microservices architecture
- Experience with AWS (EC2, S3, Lambda, RDS)
- Excellent problem-solving and communication skills

PREFERRED QUALIFICATIONS
- Master's degree in Computer Science
- Experience with GraphQL and gRPC
- Familiarity with Redis, Elasticsearch, and message queues (Kafka/RabbitMQ)
- Experience with CI/CD pipelines (GitHub Actions, GitLab CI)
- Previous experience in EdTech or HR Tech domain
- AWS Certified Solutions Architect

RESPONSIBILITIES
- Design and develop scalable backend services using Python/FastAPI
- Optimize database queries and improve API performance
- Implement automated testing and deployment pipelines
- Mentor and conduct code reviews for junior team members
- Collaborate with frontend and ML teams to integrate AI features
- Participate in on-call rotation for production systems

TOOLS & TECHNOLOGIES
- Languages: Python, SQL, TypeScript
- Frameworks: FastAPI, Django, SQLAlchemy
- Infrastructure: Docker, Kubernetes, AWS, Terraform
- Databases: PostgreSQL, Redis
- Monitoring: Prometheus, Grafana, Datadog
- Version Control: Git, GitHub
"""

MINIMAL_JOB_DESCRIPTION = """
Software Engineer
We need a software engineer who knows Python and can work with databases.
"""

LONG_JOB_DESCRIPTION = SAMPLE_JOB_DESCRIPTION * 5  # ~5x normal size


# ===== Mock successful response =====

MOCK_JOB_ANALYSIS_RESPONSE = {
    "job_title": "Senior Software Engineer - Backend",
    "required_technical_skills": [
        {"skill_name": "Python", "evidence": "Expert proficiency in Python (FastAPI, Django)", "is_required": True, "category": "technical"},
        {"skill_name": "FastAPI", "evidence": "Expert proficiency in Python (FastAPI, Django)", "is_required": True, "category": "technical"},
        {"skill_name": "Django", "evidence": "Expert proficiency in Python (FastAPI, Django)", "is_required": True, "category": "technical"},
        {"skill_name": "PostgreSQL", "evidence": "Expert proficiency in Python (FastAPI, Django) and PostgreSQL", "is_required": True, "category": "technical"},
        {"skill_name": "Docker", "evidence": "Strong experience with Docker and Kubernetes", "is_required": True, "category": "tool"},
        {"skill_name": "Kubernetes", "evidence": "Strong experience with Docker and Kubernetes", "is_required": True, "category": "tool"},
        {"skill_name": "RESTful APIs", "evidence": "Proven track record of building RESTful APIs", "is_required": True, "category": "technical"},
        {"skill_name": "Microservices", "evidence": "Proven track record of building RESTful APIs and microservices architecture", "is_required": True, "category": "technical"},
        {"skill_name": "AWS", "evidence": "Experience with AWS (EC2, S3, Lambda, RDS)", "is_required": True, "category": "technical"},
    ],
    "preferred_technical_skills": [
        {"skill_name": "GraphQL", "evidence": "Experience with GraphQL and gRPC", "is_required": False, "category": "technical"},
        {"skill_name": "gRPC", "evidence": "Experience with GraphQL and gRPC", "is_required": False, "category": "technical"},
        {"skill_name": "Redis", "evidence": "Familiarity with Redis, Elasticsearch, and message queues", "is_required": False, "category": "technical"},
        {"skill_name": "Elasticsearch", "evidence": "Familiarity with Redis, Elasticsearch, and message queues", "is_required": False, "category": "technical"},
        {"skill_name": "Kafka", "evidence": "Familiarity with Redis, Elasticsearch, and message queues (Kafka/RabbitMQ)", "is_required": False, "category": "technical"},
        {"skill_name": "RabbitMQ", "evidence": "Familiarity with Redis, Elasticsearch, and message queues (Kafka/RabbitMQ)", "is_required": False, "category": "technical"},
        {"skill_name": "CI/CD", "evidence": "Experience with CI/CD pipelines (GitHub Actions, GitLab CI)", "is_required": False, "category": "tool"},
    ],
    "soft_skills": [
        {"skill_name": "Problem solving", "evidence": "Excellent problem-solving and communication skills", "is_required": True, "category": "soft"},
        {"skill_name": "Communication", "evidence": "Excellent problem-solving and communication skills", "is_required": True, "category": "soft"},
        {"skill_name": "Mentoring", "evidence": "Mentor and conduct code reviews for junior team members", "is_required": True, "category": "soft"},
    ],
    "education_requirements": [
        {
            "degree": "Bachelor's degree in Computer Science or related field",
            "is_required": True,
            "field_of_study": "Computer Science",
            "evidence": "Bachelor's degree in Computer Science or related field"
        },
        {
            "degree": "Master's degree in Computer Science",
            "is_required": False,
            "field_of_study": "Computer Science",
            "evidence": "Master's degree in Computer Science"
        }
    ],
    "experience_requirements": [
        {
            "years_required": 5,
            "years_preferred": None,
            "is_required": True,
            "description": "5+ years of professional software development experience",
            "evidence": "5+ years of professional software development experience"
        }
    ],
    "responsibilities": [
        {
            "description": "Design and develop scalable backend services using Python/FastAPI",
            "evidence": "Design and develop scalable backend services using Python/FastAPI",
            "category": "technical"
        },
        {
            "description": "Optimize database queries and improve API performance",
            "evidence": "Optimize database queries and improve API performance",
            "category": "technical"
        },
        {
            "description": "Implement automated testing and deployment pipelines",
            "evidence": "Implement automated testing and deployment pipelines",
            "category": "technical"
        },
        {
            "description": "Mentor and conduct code reviews for junior team members",
            "evidence": "Mentor and conduct code reviews for junior team members",
            "category": "leadership"
        },
        {
            "description": "Collaborate with frontend and ML teams to integrate AI features",
            "evidence": "Collaborate with frontend and ML teams to integrate AI features",
            "category": "technical"
        },
        {
            "description": "Participate in on-call rotation for production systems",
            "evidence": "Participate in on-call rotation for production systems",
            "category": "operations"
        }
    ],
    "tools_technologies": [
        {"skill_name": "Python", "evidence": "Languages: Python, SQL, TypeScript", "is_required": True, "category": "technical"},
        {"skill_name": "SQL", "evidence": "Languages: Python, SQL, TypeScript", "is_required": True, "category": "technical"},
        {"skill_name": "TypeScript", "evidence": "Languages: Python, SQL, TypeScript", "is_required": True, "category": "technical"},
        {"skill_name": "FastAPI", "evidence": "Frameworks: FastAPI, Django, SQLAlchemy", "is_required": True, "category": "technical"},
        {"skill_name": "Django", "evidence": "Frameworks: FastAPI, Django, SQLAlchemy", "is_required": True, "category": "technical"},
        {"skill_name": "SQLAlchemy", "evidence": "Frameworks: FastAPI, Django, SQLAlchemy", "is_required": True, "category": "technical"},
        {"skill_name": "Docker", "evidence": "Infrastructure: Docker, Kubernetes, AWS, Terraform", "is_required": True, "category": "tool"},
        {"skill_name": "Kubernetes", "evidence": "Infrastructure: Docker, Kubernetes, AWS, Terraform", "is_required": True, "category": "tool"},
        {"skill_name": "AWS", "evidence": "Infrastructure: Docker, Kubernetes, AWS, Terraform", "is_required": True, "category": "tool"},
        {"skill_name": "Terraform", "evidence": "Infrastructure: Docker, Kubernetes, AWS, Terraform", "is_required": True, "category": "tool"},
        {"skill_name": "PostgreSQL", "evidence": "Databases: PostgreSQL, Redis", "is_required": True, "category": "technical"},
        {"skill_name": "Redis", "evidence": "Databases: PostgreSQL, Redis", "is_required": True, "category": "technical"},
        {"skill_name": "Prometheus", "evidence": "Monitoring: Prometheus, Grafana, Datadog", "is_required": True, "category": "tool"},
        {"skill_name": "Grafana", "evidence": "Monitoring: Prometheus, Grafana, Datadog", "is_required": True, "category": "tool"},
        {"skill_name": "Datadog", "evidence": "Monitoring: Prometheus, Grafana, Datadog", "is_required": True, "category": "tool"},
        {"skill_name": "Git", "evidence": "Version Control: Git, GitHub", "is_required": True, "category": "tool"},
        {"skill_name": "GitHub", "evidence": "Version Control: Git, GitHub", "is_required": True, "category": "tool"},
    ],
    "important_qualifications": [
        {
            "name": "AWS Certified Solutions Architect",
            "is_required": False,
            "evidence": "AWS Certified Solutions Architect"
        }
    ],
    "missing_information": ["Salary range", "Remote work policy", "Visa sponsorship details"],
    "analysis_notes": "Comprehensive job description with clear required and preferred sections. Good detail on technologies and responsibilities."
}


# ===== Tests =====

class TestAnalyzeJobDescription:
    """Tests for the analyze_job_description function."""

    def test_analyze_job_description_success(self, mock_factory, mock_provider):
        """Test successful job description analysis with all fields populated."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_JOB_ANALYSIS_RESPONSE)

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        assert isinstance(result, JobAnalysisResponse)
        # Job title
        assert result.job_title == "Senior Software Engineer - Backend"
        # Required technical skills
        assert len(result.required_technical_skills) == 9
        python_skill = next(s for s in result.required_technical_skills if s.skill_name == "Python")
        assert python_skill.is_required is True
        assert python_skill.evidence == "Expert proficiency in Python (FastAPI, Django)"
        # Preferred technical skills
        assert len(result.preferred_technical_skills) == 7
        graphql_skill = next(s for s in result.preferred_technical_skills if s.skill_name == "GraphQL")
        assert graphql_skill.is_required is False
        # Soft skills
        assert len(result.soft_skills) == 3
        # Education requirements
        assert len(result.education_requirements) == 2
        bachelor = result.education_requirements[0]
        assert bachelor.is_required is True
        assert bachelor.degree == "Bachelor's degree in Computer Science or related field"
        master = result.education_requirements[1]
        assert master.is_required is False
        # Experience requirements
        assert len(result.experience_requirements) == 1
        exp = result.experience_requirements[0]
        assert exp.years_required == 5
        assert exp.is_required is True
        # Responsibilities
        assert len(result.responsibilities) == 6
        # Tools & technologies
        assert len(result.tools_technologies) == 17
        # Important qualifications
        assert len(result.important_qualifications) == 1
        assert result.important_qualifications[0].name == "AWS Certified Solutions Architect"
        assert result.important_qualifications[0].is_required is False
        # Missing info
        assert "Salary range" in result.missing_information
        # Notes
        assert result.analysis_notes is not None

    def test_required_vs_preferred_skills_distinction(self, mock_factory, mock_provider):
        """Test that required and preferred skills are correctly distinguished."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_JOB_ANALYSIS_RESPONSE)

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        # All required skills should have is_required=True
        for skill in result.required_technical_skills:
            assert skill.is_required is True

        # All preferred skills should have is_required=False
        for skill in result.preferred_technical_skills:
            assert skill.is_required is False

    def test_missing_job_title(self, mock_factory, mock_provider):
        """Test handling when job title is missing from AI response."""
        response = {k: v for k, v in MOCK_JOB_ANALYSIS_RESPONSE.items() if k != "job_title"}
        mock_provider.generate_text.return_value = json.dumps(response)

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        assert result.job_title is None

    def test_missing_education_requirements(self, mock_factory, mock_provider):
        """Test handling when education requirements are missing."""
        response = {**MOCK_JOB_ANALYSIS_RESPONSE, "education_requirements": []}
        mock_provider.generate_text.return_value = json.dumps(response)

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        assert result.education_requirements == []

    def test_missing_experience_requirements(self, mock_factory, mock_provider):
        """Test handling when experience requirements are missing."""
        response = {**MOCK_JOB_ANALYSIS_RESPONSE, "experience_requirements": []}
        mock_provider.generate_text.return_value = json.dumps(response)

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        assert result.experience_requirements == []

    def test_empty_input_raises(self):
        """Test that empty job description text raises ValueError."""
        with pytest.raises(ValueError, match="Job description text cannot be empty"):
            analyze_job_description("")

        with pytest.raises(ValueError):
            analyze_job_description("   ")

    def test_poorly_formatted_input(self, mock_factory, mock_provider):
        """Test handling of poorly formatted/unstructured job description."""
        mock_provider.generate_text.return_value = json.dumps({
            "job_title": "Software Engineer",
            "required_technical_skills": [{"skill_name": "Python", "evidence": "knows Python", "is_required": True, "category": "technical"}],
            "preferred_technical_skills": [],
            "soft_skills": [],
            "education_requirements": [],
            "experience_requirements": [],
            "responsibilities": [],
            "tools_technologies": [],
            "important_qualifications": [],
            "missing_information": ["Clear requirements", "Structured format"],
            "analysis_notes": "Minimal unstructured input"
        })

        result = analyze_job_description(MINIMAL_JOB_DESCRIPTION)

        assert isinstance(result, JobAnalysisResponse)
        assert result.job_title == "Software Engineer"
        assert len(result.required_technical_skills) == 1

    def test_long_job_description_handling(self, mock_factory, mock_provider):
        """Test handling of very long job description text."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_JOB_ANALYSIS_RESPONSE)

        result = analyze_job_description(LONG_JOB_DESCRIPTION)

        assert isinstance(result, JobAnalysisResponse)
        assert result.job_title == "Senior Software Engineer - Backend"
        assert len(result.required_technical_skills) == 9

    def test_malformed_json_raises(self, mock_factory, mock_provider):
        """Test that malformed JSON raises MalformedResponseError."""
        mock_provider.generate_text.return_value = "not valid json {{{"

        with pytest.raises(MalformedResponseError) as exc_info:
            analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        assert "Failed to parse job analysis JSON" in str(exc_info.value)

    def test_invalid_pydantic_output(self, mock_factory, mock_provider):
        """Test handling of invalid Pydantic output (missing required fields)."""
        # Provide response missing some arrays - should still work with defaults
        mock_provider.generate_text.return_value = json.dumps({
            "job_title": "Test Job",
            "required_technical_skills": [],
            "preferred_technical_skills": [],
            "soft_skills": [],
            "education_requirements": [],
            "experience_requirements": [],
            "responsibilities": [],
            "tools_technologies": [],
            "important_qualifications": [],
            "missing_information": [],
            "analysis_notes": "Minimal response"
        })

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        assert isinstance(result, JobAnalysisResponse)
        assert result.job_title == "Test Job"
        assert result.required_technical_skills == []

    def test_provider_error_propagation(self, mock_factory, mock_provider):
        """Test that provider errors are properly propagated."""
        from ..exceptions import AuthenticationError
        mock_provider.generate_text.side_effect = AuthenticationError("Invalid API key")

        with pytest.raises(AuthenticationError, match="Invalid API key"):
            analyze_job_description(SAMPLE_JOB_DESCRIPTION)

    def test_provider_override(self, mock_factory, mock_provider):
        """Test that provider_override parameter is passed through."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_JOB_ANALYSIS_RESPONSE)

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION, provider_override="groq")

        assert isinstance(result, JobAnalysisResponse)

    def test_provider_override_factory_integration(self):
        """Test that provider_override is actually passed to ProviderFactory (real test, no mock)."""
        # This test verifies the real factory's invalid-provider behavior
        from ..exceptions import ProviderError
        with pytest.raises(ProviderError):
            analyze_job_description("Some job description text", provider_override="nonexistent_provider")

    def test_response_model_validation(self, mock_factory, mock_provider):
        """Test that Pydantic validation works on response."""
        # Provide response with extra fields - should be ignored by Pydantic
        mock_provider.generate_text.return_value = json.dumps({
            **MOCK_JOB_ANALYSIS_RESPONSE,
            "extra_field": "should_be_ignored"
        })

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)
        assert isinstance(result, JobAnalysisResponse)

    def test_evidence_matching_original_text(self, mock_factory, mock_provider):
        """Test that evidence matches original job description text."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_JOB_ANALYSIS_RESPONSE)

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        # Check that evidence strings appear in or relate to the original text
        for skill in result.required_technical_skills:
            assert skill.evidence is not None
            # Evidence should be a substring or close match to original text
            assert len(skill.evidence) > 0
            # Verify normalized evidence appears in normalized job description
            assert _normalize_ws(skill.evidence) in _normalize_ws(SAMPLE_JOB_DESCRIPTION)

        for edu in result.education_requirements:
            assert edu.evidence is not None
            assert _normalize_ws(edu.evidence) in _normalize_ws(SAMPLE_JOB_DESCRIPTION)

        for exp in result.experience_requirements:
            assert exp.evidence is not None
            assert _normalize_ws(exp.evidence) in _normalize_ws(SAMPLE_JOB_DESCRIPTION)

        for resp in result.responsibilities:
            assert resp.evidence is not None
            assert _normalize_ws(resp.evidence) in _normalize_ws(SAMPLE_JOB_DESCRIPTION)

    def test_fabricated_evidence_raises(self, mock_factory, mock_provider):
        """Test that fabricated evidence (not in original text) raises MalformedResponseError."""
        # Response with evidence that does NOT appear in the original job description
        response = {
            "job_title": "Test Job",
            "required_technical_skills": [
                {"skill_name": "Python", "evidence": "This skill is NOT in the job description", "is_required": True, "category": "technical"},
                {"skill_name": "FastAPI", "evidence": "Expert proficiency in Python (FastAPI, Django)", "is_required": True, "category": "technical"},
            ],
            "preferred_technical_skills": [],
            "soft_skills": [],
            "education_requirements": [],
            "experience_requirements": [],
            "responsibilities": [],
            "tools_technologies": [],
            "important_qualifications": [],
            "missing_information": [],
            "analysis_notes": "Test"
        }
        mock_provider.generate_text.return_value = json.dumps(response)

        with pytest.raises(MalformedResponseError, match="Fabricated evidence detected"):
            analyze_job_description(SAMPLE_JOB_DESCRIPTION)

    def test_valid_evidence_passes(self, mock_factory, mock_provider):
        """Test that evidence appearing in the original text passes validation."""
        response = {
            "job_title": "Test Job",
            "required_technical_skills": [
                {"skill_name": "Python", "evidence": "Python", "is_required": True, "category": "technical"},
            ],
            "preferred_technical_skills": [],
            "soft_skills": [],
            "education_requirements": [],
            "experience_requirements": [],
            "responsibilities": [],
            "tools_technologies": [],
            "important_qualifications": [],
            "missing_information": [],
            "analysis_notes": "Test"
        }
        mock_provider.generate_text.return_value = json.dumps(response)

        # MINIMAL_JOB_DESCRIPTION contains "Python"
        result = analyze_job_description(MINIMAL_JOB_DESCRIPTION)

        assert isinstance(result, JobAnalysisResponse)
        assert len(result.required_technical_skills) == 1

    def test_provider_override_with_invalid_provider(self, mock_factory, mock_provider):
        """Test behavior when invalid provider override is used."""
        from ..exceptions import ProviderError
        mock_provider.generate_text.side_effect = ProviderError("Unsupported provider")

        with pytest.raises(ProviderError):
            analyze_job_description(SAMPLE_JOB_DESCRIPTION, provider_override="invalid_provider")

    def test_markdown_code_fence_cleanup(self, mock_factory, mock_provider):
        """Test that markdown code fences are stripped from response."""
        response_with_fences = f"```json\n{json.dumps(MOCK_JOB_ANALYSIS_RESPONSE)}\n```"
        mock_provider.generate_text.return_value = response_with_fences

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)
        assert isinstance(result, JobAnalysisResponse)

    def test_trailing_whitespace_handling(self, mock_factory, mock_provider):
        """Test handling of trailing whitespace in response."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_JOB_ANALYSIS_RESPONSE) + "   \n\n"

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)
        assert isinstance(result, JobAnalysisResponse)

    def test_whitespace_in_evidence_passes(self, mock_factory, mock_provider):
        """Test that evidence with different whitespace still passes validation."""
        # The job description has "Python (FastAPI, Django)" - evidence with extra spaces should still match
        response = {
            "job_title": "Test Job",
            "required_technical_skills": [
                {"skill_name": "Python", "evidence": "Python   (FastAPI, Django)  ", "is_required": True, "category": "technical"},
            ],
            "preferred_technical_skills": [],
            "soft_skills": [],
            "education_requirements": [],
            "experience_requirements": [],
            "responsibilities": [],
            "tools_technologies": [],
            "important_qualifications": [],
            "missing_information": [],
            "analysis_notes": "Test"
        }
        mock_provider.generate_text.return_value = json.dumps(response)

        # SAMPLE_JOB_DESCRIPTION contains "Expert proficiency in Python (FastAPI, Django)"
        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        assert isinstance(result, JobAnalysisResponse)
        assert len(result.required_technical_skills) == 1
        # Normalized evidence should match
        assert _normalize_ws(result.required_technical_skills[0].evidence) in _normalize_ws(SAMPLE_JOB_DESCRIPTION)

    def test_education_is_required_flag(self, mock_factory, mock_provider):
        """Test that education is_required flag works correctly."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_JOB_ANALYSIS_RESPONSE)

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        bachelor = next(e for e in result.education_requirements if "Bachelor" in e.degree)
        assert bachelor.is_required is True

        master = next(e for e in result.education_requirements if "Master" in e.degree)
        assert master.is_required is False

    def test_experience_years_required_vs_preferred(self, mock_factory, mock_provider):
        """Test experience requirements distinguish required vs preferred years."""
        response = {
            "job_title": "Test Job",
            "required_technical_skills": [],
            "preferred_technical_skills": [],
            "soft_skills": [],
            "education_requirements": [],
            "experience_requirements": [
                {
                    "years_required": 5,
                    "years_preferred": 7,
                    "is_required": True,
                    "description": "5+ years required, 7+ preferred",
                    "evidence": "5+ years of professional software development experience"
                }
            ],
            "responsibilities": [],
            "tools_technologies": [],
            "important_qualifications": [],
            "missing_information": [],
            "analysis_notes": "Test"
        }
        mock_provider.generate_text.return_value = json.dumps(response)

        # SAMPLE_JOB_DESCRIPTION contains "5+ years of professional software development experience"
        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        exp = result.experience_requirements[0]
        assert exp.years_required == 5
        assert exp.years_preferred == 7
        assert exp.is_required is True

    def test_responsibility_categories(self, mock_factory, mock_provider):
        """Test that responsibilities can have categories."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_JOB_ANALYSIS_RESPONSE)

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        categories = set(r.category for r in result.responsibilities if r.category)
        assert "technical" in categories
        assert "leadership" in categories
        assert "operations" in categories

    def test_qualification_required_vs_preferred(self, mock_factory, mock_provider):
        """Test qualifications distinguish required vs preferred."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_JOB_ANALYSIS_RESPONSE)

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        aws_cert = result.important_qualifications[0]
        assert aws_cert.name == "AWS Certified Solutions Architect"
        assert aws_cert.is_required is False

    def test_tools_technologies_category(self, mock_factory, mock_provider):
        """Test tools_technologies have proper categories."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_JOB_ANALYSIS_RESPONSE)

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        tool_categories = set(t.category for t in result.tools_technologies)
        assert "technical" in tool_categories
        assert "tool" in tool_categories

    def test_partial_data_handling(self, mock_factory, mock_provider):
        """Test handling when some optional fields are missing from AI response."""
        minimal_response = {
            "job_title": "Minimal Job",
            "required_technical_skills": [{"skill_name": "Python", "evidence": "Python", "is_required": True, "category": "technical"}],
            "preferred_technical_skills": [],
            "soft_skills": [],
            "education_requirements": [],
            "experience_requirements": [],
            "responsibilities": [],
            "tools_technologies": [],
            "important_qualifications": [],
            "missing_information": [],
            "analysis_notes": "Minimal"
        }
        mock_provider.generate_text.return_value = json.dumps(minimal_response)

        result = analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        assert result.job_title == "Minimal Job"
        assert len(result.required_technical_skills) == 1
        assert result.preferred_technical_skills == []
        assert result.analysis_notes == "Minimal"

    def test_job_analysis_request_whitespace_only_raises(self):
        """Test that JobDescriptionAnalysisRequest rejects whitespace-only job description text."""
        from ..schemas.ai_schemas import JobDescriptionAnalysisRequest
        with pytest.raises(ValueError, match="Job description text cannot be empty or whitespace-only."):
            JobDescriptionAnalysisRequest(job_description_text="   ", provider_override=None)

    def test_job_analysis_request_empty_raises(self):
        """Test that JobDescriptionAnalysisRequest rejects empty job description text."""
        from ..schemas.ai_schemas import JobDescriptionAnalysisRequest
        with pytest.raises(ValueError, match="Job description text cannot be empty or whitespace-only."):
            JobDescriptionAnalysisRequest(job_description_text="", provider_override=None)

    def test_provider_response_none_raises(self, mock_factory, mock_provider):
        """Test that None provider response raises MalformedResponseError."""
        mock_provider.generate_text.return_value = None

        with pytest.raises(MalformedResponseError, match="Provider returned an invalid response"):
            analyze_job_description(SAMPLE_JOB_DESCRIPTION)

    def test_provider_response_empty_raises(self, mock_factory, mock_provider):
        """Test that empty string provider response raises MalformedResponseError."""
        mock_provider.generate_text.return_value = ""

        with pytest.raises(MalformedResponseError, match="Provider returned an invalid response"):
            analyze_job_description(SAMPLE_JOB_DESCRIPTION)

    def test_provider_response_non_string_raises(self, mock_factory, mock_provider):
        """Test that non-string provider response raises MalformedResponseError."""
        mock_provider.generate_text.return_value = 12345

        with pytest.raises(MalformedResponseError, match="Provider returned an invalid response"):
            analyze_job_description(SAMPLE_JOB_DESCRIPTION)

    def test_experience_years_negative_rejected(self, mock_factory, mock_provider):
        """Test that negative years_required/years_preferred are rejected by Pydantic ge=0."""
        response = {
            "job_title": "Test Job",
            "required_technical_skills": [],
            "preferred_technical_skills": [],
            "soft_skills": [],
            "education_requirements": [],
            "experience_requirements": [
                {
                    "years_required": -1,
                    "years_preferred": -5,
                    "is_required": True,
                    "description": "Negative years",
                    "evidence": "5+ years of professional software development experience"
                }
            ],
            "responsibilities": [],
            "tools_technologies": [],
            "important_qualifications": [],
            "missing_information": [],
            "analysis_notes": "Test"
        }
        mock_provider.generate_text.return_value = json.dumps(response)

        with pytest.raises(Exception) as exc_info:
            analyze_job_description(SAMPLE_JOB_DESCRIPTION)

        # Should be a validation error from Pydantic (ValueError or similar)
        assert "years_required" in str(exc_info.value).lower() or "years_preferred" in str(exc_info.value).lower() or "validation" in str(exc_info.value).lower() or "ge" in str(exc_info.value).lower()

    def test_null_lists_and_evidence_case_punctuation_normalization(self, mock_factory, mock_provider):
        """Valid Gemini job analysis with null arrays, string years, and case/quote differences succeeds."""
        jd_with_unicode = (
            "Senior Backend Engineer\n"
            "Requirements: Bachelor\u2019s degree in Computer Science, 2+ years of Python, FastAPI, and PostgreSQL."
        )
        payload = {
            "job_title": "Senior Backend Engineer",
            "required_technical_skills": [
                {
                    "skill_name": "Python",
                    "evidence": "2+ years of python, fastapi.",
                    "is_required": None,
                    "category": "technical",
                }
            ],
            "preferred_technical_skills": None,
            "soft_skills": None,
            "education_requirements": [
                {
                    "degree": "Bachelor's degree in Computer Science",
                    "is_required": None,
                    "field_of_study": "Computer Science",
                    "evidence": "bachelor's degree in computer science",
                }
            ],
            "experience_requirements": [
                {
                    "years_required": "2+",
                    "years_preferred": None,
                    "is_required": True,
                    "description": "2+ years",
                    "evidence": "2+ years of Python",
                }
            ],
            "responsibilities": None,
            "tools_technologies": None,
            "important_qualifications": None,
            "missing_information": None,
        }
        mock_provider.generate_text.return_value = json.dumps(payload)

        result = analyze_job_description(jd_with_unicode)

        assert result.required_technical_skills[0].skill_name == "Python"
        assert result.required_technical_skills[0].is_required is True
        assert result.preferred_technical_skills == []
        assert result.experience_requirements[0].years_required == 2
        assert mock_provider.generate_text.call_args.kwargs.get("max_tokens") == 8192

    def test_job_analysis_routes_through_groq_120b_without_gemini(self):
        """Job analysis must route through Groq openai/gpt-oss-120b even when AI_PROVIDER is gemini and GEMINI_API_KEY is empty."""
        from ..config import ai_settings

        payload = {
            "job_title": "Backend Developer",
            "required_technical_skills": [
                {"skill_name": "Python", "evidence": "Python", "is_required": True, "category": "technical"}
            ],
            "preferred_technical_skills": [],
            "soft_skills": [],
            "education_requirements": [],
            "experience_requirements": [],
            "responsibilities": [],
            "tools_technologies": [],
            "important_qualifications": [],
            "missing_information": [],
        }

        with patch("backend.app.ai.providers.factory.GeminiProvider") as mock_gemini_cls, \
             patch("backend.app.ai.providers.groq_provider.Groq") as mock_groq_cls, \
             patch.object(ai_settings, "ai_provider", "gemini"), \
             patch.object(ai_settings, "gemini_api_key", ""), \
             patch.object(ai_settings, "groq_api_key", "test-groq-key"):
            mock_client = MagicMock()
            mock_choice = MagicMock()
            mock_choice.finish_reason = "stop"
            mock_choice.message.content = json.dumps(payload)
            mock_client.chat.completions.create.return_value = MagicMock(choices=[mock_choice])
            mock_groq_cls.return_value = mock_client

            result = analyze_job_description("Backend Developer proficient in Python.")

        mock_gemini_cls.assert_not_called()
        assert mock_client.chat.completions.create.call_args.kwargs["model"] == "openai/gpt-oss-120b"
        assert result.job_title == "Backend Developer"
        assert result.required_technical_skills[0].skill_name == "Python"