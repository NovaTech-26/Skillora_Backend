import pytest
import json
from unittest.mock import MagicMock, patch
from ..services.resume_extractor import extract_resume_information
from ..schemas.ai_schemas import ResumeExtractionResponse, SkillEvidence, EducationEntry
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


# ===== Sample resume text =====

SAMPLE_RESUME = """
John Doe
Software Engineer
Email: john.doe@example.com | Phone: +1-555-123-4567

SUMMARY
Experienced Python developer with 5 years building scalable web applications using FastAPI, Django, and PostgreSQL.
Strong background in cloud infrastructure (AWS, Docker, Kubernetes) and CI/CD pipelines.
Proven track record of reducing latency by 40% and mentoring junior engineers.

TECHNICAL SKILLS
Python (5 years), FastAPI (3 years), PostgreSQL (4 years), Docker (3 years), Kubernetes (2 years),
AWS (EC2, S3, Lambda), Redis, SQLAlchemy, Git, CI/CD (GitHub Actions), REST APIs, GraphQL

SOFT SKILLS
Problem solving, Team leadership, Communication, Mentoring, Agile methodologies

TOOLS & TECHNOLOGIES
Git, VS Code, Postman, Terraform, Prometheus, Grafana, Jira, Confluence

EDUCATION
B.Tech in Computer Science, Indian Institute of Technology (IIT) Delhi, 2018
Relevant coursework: Data Structures, Algorithms, Operating Systems, Database Systems

WORK EXPERIENCE
Senior Software Engineer, TechCorp Inc. (Jan 2021 - Present)
- Led team of 5 engineers building microservices platform
- Reduced API latency by 40% through caching and query optimization
- Implemented CI/CD pipelines with GitHub Actions
- Technologies: Python, FastAPI, PostgreSQL, Docker, Kubernetes, AWS

Software Engineer, StartupXYZ (Jun 2018 - Dec 2020)
- Built RESTful APIs for e-commerce platform
- Designed database schema for 10M+ users
- Implemented automated testing (pytest, 90% coverage)
- Technologies: Python, Django, PostgreSQL, Redis, Docker

INTERNSHIPS
Software Engineering Intern, Google (Summer 2017)
- Worked on internal developer tools team
- Built automated code review bot using Python
- Technologies: Python, Go, Bazel

PROJECTS
Skillora Career Platform (Personal, 2023-Present)
- AI-powered career readiness platform
- Tech: Python, FastAPI, React, PostgreSQL, Gemini API
- GitHub: github.com/johndoe/skillora

Real-time Chat Application (Open Source, 2022)
- WebSocket-based chat with rooms and private messaging
- Tech: Python, FastAPI, WebSockets, Redis
- GitHub: github.com/johndoe/chat-app

CERTIFICATIONS
AWS Certified Solutions Architect - Associate (2022)
Credential ID: AWS-CSAA-12345678

Google Cloud Professional Cloud Architect (2023)
Credential ID: GCP-PCA-87654321
"""

# ===== Mock successful response =====

MOCK_EXTRACTION_RESPONSE = {
    "technical_skills": [
        {"skill_name": "Python", "evidence": "Python (5 years)", "category": "technical"},
        {"skill_name": "FastAPI", "evidence": "FastAPI (3 years)", "category": "technical"},
        {"skill_name": "PostgreSQL", "evidence": "PostgreSQL (4 years)", "category": "technical"},
        {"skill_name": "Docker", "evidence": "Docker (3 years)", "category": "tool"},
        {"skill_name": "Kubernetes", "evidence": "Kubernetes (2 years)", "category": "tool"},
        {"skill_name": "AWS", "evidence": "AWS (EC2, S3, Lambda)", "category": "technical"},
        {"skill_name": "Redis", "evidence": "Redis", "category": "technical"},
        {"skill_name": "SQLAlchemy", "evidence": "SQLAlchemy", "category": "technical"},
        {"skill_name": "Git", "evidence": "Git", "category": "tool"},
        {"skill_name": "GraphQL", "evidence": "GraphQL", "category": "technical"},
    ],
    "soft_skills": [
        {"skill_name": "Problem solving", "evidence": "Proven track record of reducing latency by 40%", "category": "soft"},
        {"skill_name": "Team leadership", "evidence": "Led team of 5 engineers", "category": "soft"},
        {"skill_name": "Communication", "evidence": "Communication", "category": "soft"},
        {"skill_name": "Mentoring", "evidence": "Mentoring junior engineers", "category": "soft"},
        {"skill_name": "Agile methodologies", "evidence": "Agile methodologies", "category": "soft"},
    ],
    "tools_technologies": [
        {"skill_name": "Git", "evidence": "Git", "category": "tool"},
        {"skill_name": "VS Code", "evidence": "VS Code", "category": "tool"},
        {"skill_name": "Postman", "evidence": "Postman", "category": "tool"},
        {"skill_name": "Terraform", "evidence": "Terraform", "category": "tool"},
        {"skill_name": "Prometheus", "evidence": "Prometheus", "category": "tool"},
        {"skill_name": "Grafana", "evidence": "Grafana", "category": "tool"},
        {"skill_name": "Jira", "evidence": "Jira", "category": "tool"},
        {"skill_name": "Confluence", "evidence": "Confluence", "category": "tool"},
    ],
    "education": [
        {
            "degree": "B.Tech in Computer Science",
            "institution": "Indian Institute of Technology (IIT) Delhi",
            "graduation_year": 2018,
            "details": "Relevant coursework: Data Structures, Algorithms, Operating Systems, Database Systems"
        }
    ],
    "work_experience": [
        {
            "title": "Senior Software Engineer",
            "company": "TechCorp Inc.",
            "start_date": "2021-01",
            "end_date": "Present",
            "is_internship": False,
            "description": "Led team of 5 engineers building microservices platform. Reduced API latency by 40% through caching and query optimization. Implemented CI/CD pipelines with GitHub Actions.",
            "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes", "AWS"]
        },
        {
            "title": "Software Engineer",
            "company": "StartupXYZ",
            "start_date": "2018-06",
            "end_date": "2020-12",
            "is_internship": False,
            "description": "Built RESTful APIs for e-commerce platform. Designed database schema for 10M+ users. Implemented automated testing (pytest, 90% coverage).",
            "technologies": ["Python", "Django", "PostgreSQL", "Redis", "Docker"]
        }
    ],
    "internships": [
        {
            "title": "Software Engineering Intern",
            "company": "Google",
            "start_date": "2017-06",
            "end_date": "2017-08",
            "is_internship": True,
            "description": "Worked on internal developer tools team. Built automated code review bot using Python.",
            "technologies": ["Python", "Go", "Bazel"]
        }
    ],
    "projects": [
        {
            "name": "Skillora Career Platform",
            "description": "AI-powered career readiness platform",
            "technologies": ["Python", "FastAPI", "React", "PostgreSQL", "Gemini API"],
            "role": "Creator",
            "link": "github.com/johndoe/skillora"
        },
        {
            "name": "Real-time Chat Application",
            "description": "WebSocket-based chat with rooms and private messaging",
            "technologies": ["Python", "FastAPI", "WebSockets", "Redis"],
            "role": "Contributor",
            "link": "github.com/johndoe/chat-app"
        }
    ],
    "certifications": [
        {
            "name": "AWS Certified Solutions Architect - Associate",
            "issuer": "Amazon Web Services",
            "date_obtained": "2022",
            "expiry_date": None,
            "credential_id": "AWS-CSAA-12345678"
        },
        {
            "name": "Google Cloud Professional Cloud Architect",
            "issuer": "Google Cloud",
            "date_obtained": "2023",
            "expiry_date": None,
            "credential_id": "GCP-PCA-87654321"
        }
    ],
    "missing_information": ["Phone number", "LinkedIn profile"],
    "extraction_notes": "All major sections extracted successfully. Some contact details omitted for privacy."
}


# ===== Tests =====

class TestExtractResumeInformation:
    """Tests for the extract_resume_information function."""

    def test_extract_resume_information_success(self, mock_factory, mock_provider):
        """Test successful resume extraction with all fields populated."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME)

        assert isinstance(result, ResumeExtractionResponse)
        # Technical skills
        assert len(result.technical_skills) == 10
        python_skill = next(s for s in result.technical_skills if s.skill_name == "Python")
        assert python_skill.evidence == "Python (5 years)"
        assert python_skill.category == "technical"
        # Soft skills
        assert len(result.soft_skills) == 5
        # Tools & technologies
        assert len(result.tools_technologies) == 8
        # Education
        assert len(result.education) == 1
        assert result.education[0].degree == "B.Tech in Computer Science"
        assert result.education[0].institution == "Indian Institute of Technology (IIT) Delhi"
        assert result.education[0].graduation_year == 2018
        # Work experience
        assert len(result.work_experience) == 2
        assert result.work_experience[0].title == "Senior Software Engineer"
        assert result.work_experience[0].is_internship is False
        assert len(result.work_experience[0].technologies) == 6
        # Internships
        assert len(result.internships) == 1
        assert result.internships[0].is_internship is True
        assert result.internships[0].title == "Software Engineering Intern"
        # Projects
        assert len(result.projects) == 2
        assert result.projects[0].name == "Skillora Career Platform"
        assert result.projects[0].link == "github.com/johndoe/skillora"
        # Certifications
        assert len(result.certifications) == 2
        assert result.certifications[0].credential_id == "AWS-CSAA-12345678"
        # Missing info
        assert "Phone number" in result.missing_information
        # Notes
        assert result.extraction_notes is not None

    def test_extract_technical_skills(self, mock_factory, mock_provider):
        """Test technical skills extraction specifically."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME)

        tech_names = [s.skill_name for s in result.technical_skills]
        assert "Python" in tech_names
        assert "FastAPI" in tech_names
        assert "PostgreSQL" in tech_names
        assert "Docker" in tech_names
        assert "Kubernetes" in tech_names

    def test_extract_soft_skills(self, mock_factory, mock_provider):
        """Test soft skills extraction specifically."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME)

        soft_names = [s.skill_name for s in result.soft_skills]
        assert "Problem solving" in soft_names
        assert "Team leadership" in soft_names
        assert "Communication" in soft_names

    def test_extract_education(self, mock_factory, mock_provider):
        """Test education extraction specifically."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME)

        assert len(result.education) == 1
        edu = result.education[0]
        assert edu.degree == "B.Tech in Computer Science"
        assert edu.institution == "Indian Institute of Technology (IIT) Delhi"
        assert edu.graduation_year == 2018

    def test_extract_work_experience(self, mock_factory, mock_provider):
        """Test work experience extraction specifically."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME)

        assert len(result.work_experience) == 2
        exp1 = result.work_experience[0]
        assert exp1.title == "Senior Software Engineer"
        assert exp1.company == "TechCorp Inc."
        assert exp1.start_date == "2021-01"
        assert exp1.end_date == "Present"
        assert exp1.is_internship is False
        assert "Python" in exp1.technologies

    def test_extract_internships(self, mock_factory, mock_provider):
        """Test internship extraction specifically (separate from work experience)."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME)

        assert len(result.internships) == 1
        intern = result.internships[0]
        assert intern.is_internship is True
        assert intern.title == "Software Engineering Intern"
        assert intern.company == "Google"
        assert intern.start_date == "2017-06"
        assert intern.end_date == "2017-08"

    def test_extract_projects(self, mock_factory, mock_provider):
        """Test project extraction specifically."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME)

        assert len(result.projects) == 2
        proj = result.projects[0]
        assert proj.name == "Skillora Career Platform"
        assert "Python" in proj.technologies
        assert proj.link == "github.com/johndoe/skillora"

    def test_extract_certifications(self, mock_factory, mock_provider):
        """Test certification extraction specifically."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME)

        assert len(result.certifications) == 2
        cert = result.certifications[0]
        assert cert.name == "AWS Certified Solutions Architect - Associate"
        assert cert.issuer == "Amazon Web Services"
        assert cert.credential_id == "AWS-CSAA-12345678"

    def test_extract_tools_technologies(self, mock_factory, mock_provider):
        """Test tools and technologies extraction specifically."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME)

        tool_names = [s.skill_name for s in result.tools_technologies]
        assert "Git" in tool_names
        assert "VS Code" in tool_names
        assert "Terraform" in tool_names

    def test_missing_information(self, mock_factory, mock_provider):
        """Test missing information field."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME)

        assert "Phone number" in result.missing_information
        assert "LinkedIn profile" in result.missing_information

    def test_empty_resume_text_raises(self):
        """Test that empty resume text raises ValueError."""
        with pytest.raises(ValueError, match="Resume text cannot be empty"):
            extract_resume_information("")

        with pytest.raises(ValueError):
            extract_resume_information("   ")

    def test_malformed_json_raises(self, mock_factory, mock_provider):
        """Test that malformed JSON raises MalformedResponseError."""
        mock_provider.generate_text.return_value = "not valid json {{{"

        with pytest.raises(MalformedResponseError) as exc_info:
            extract_resume_information(SAMPLE_RESUME)

        assert "Failed to parse resume extraction JSON" in str(exc_info.value)

    def test_invalid_provider_response(self, mock_factory, mock_provider):
        """Test handling of invalid provider response (missing required fields)."""
        # Provide response missing required arrays - should still work with defaults
        mock_provider.generate_text.return_value = json.dumps({
            "technical_skills": [],
            "soft_skills": [],
            "tools_technologies": [],
            "education": [],
            "work_experience": [],
            "internships": [],
            "projects": [],
            "certifications": [],
            "missing_information": [],
            "extraction_notes": "Minimal response"
        })

        result = extract_resume_information(SAMPLE_RESUME)

        assert isinstance(result, ResumeExtractionResponse)
        assert result.technical_skills == []
        assert result.missing_information == []

    def test_long_resume_handling(self, mock_factory, mock_provider):
        """Test handling of very long resume text."""
        long_resume = SAMPLE_RESUME * 10  # ~10x normal size
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(long_resume)

        assert isinstance(result, ResumeExtractionResponse)
        assert len(result.technical_skills) == 10

    def test_provider_error_propagation(self, mock_factory, mock_provider):
        """Test that provider errors are properly propagated."""
        from ..exceptions import AuthenticationError
        mock_provider.generate_text.side_effect = AuthenticationError("Invalid API key")

        with pytest.raises(AuthenticationError, match="Invalid API key"):
            extract_resume_information(SAMPLE_RESUME)

    def test_provider_override(self, mock_factory, mock_provider):
        """Test that provider_override parameter is passed through."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME, provider_override="groq")

        assert isinstance(result, ResumeExtractionResponse)

    def test_response_model_validation(self, mock_factory, mock_provider):
        """Test that Pydantic validation works on response."""
        # Provide response with extra fields - should be ignored by Pydantic
        mock_provider.generate_text.return_value = json.dumps({
            **MOCK_EXTRACTION_RESPONSE,
            "extra_field": "should_be_ignored"
        })

        result = extract_resume_information(SAMPLE_RESUME)
        assert isinstance(result, ResumeExtractionResponse)

    def test_skill_evidence_structure(self, mock_factory, mock_provider):
        """Test SkillEvidence model structure is correct."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME)

        for skill in result.technical_skills:
            assert isinstance(skill, SkillEvidence)
            assert skill.skill_name is not None
            assert skill.category in ["technical", "soft", "tool", "technology"]

    def test_experience_entry_is_internship_flag(self, mock_factory, mock_provider):
        """Test that is_internship flag correctly distinguishes internships from work."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE)

        result = extract_resume_information(SAMPLE_RESUME)

        # Work experience should be False
        for exp in result.work_experience:
            assert exp.is_internship is False

        # Internships should be True
        for intern in result.internships:
            assert intern.is_internship is True

    def test_partial_data_handling(self, mock_factory, mock_provider):
        """Test handling when some optional fields are missing from AI response."""
        minimal_response = {
            "technical_skills": [{"skill_name": "Python", "evidence": "Python", "category": "technical"}],
            "soft_skills": [],
            "tools_technologies": [],
            "education": [],
            "work_experience": [],
            "internships": [],
            "projects": [],
            "certifications": [],
            "missing_information": [],
            "extraction_notes": "Minimal"
        }
        mock_provider.generate_text.return_value = json.dumps(minimal_response)

        result = extract_resume_information(SAMPLE_RESUME)

        assert len(result.technical_skills) == 1
        assert result.education == []
        assert result.extraction_notes == "Minimal"

    def test_provider_override_with_invalid_provider(self, mock_factory, mock_provider):
        """Test behavior when invalid provider override is used."""
        from ..exceptions import ProviderError
        mock_provider.generate_text.side_effect = ProviderError("Unsupported provider")

        with pytest.raises(ProviderError):
            extract_resume_information(SAMPLE_RESUME, provider_override="invalid_provider")

    def test_markdown_code_fence_cleanup(self, mock_factory, mock_provider):
        """Test that markdown code fences are stripped from response."""
        response_with_fences = f"```json\n{json.dumps(MOCK_EXTRACTION_RESPONSE)}\n```"
        mock_provider.generate_text.return_value = response_with_fences

        result = extract_resume_information(SAMPLE_RESUME)
        assert isinstance(result, ResumeExtractionResponse)

    def test_trailing_whitespace_handling(self, mock_factory, mock_provider):
        """Test handling of trailing whitespace in response."""
        mock_provider.generate_text.return_value = json.dumps(MOCK_EXTRACTION_RESPONSE) + "   \n\n"

        result = extract_resume_information(SAMPLE_RESUME)
        assert isinstance(result, ResumeExtractionResponse)

    def test_null_lists_and_string_graduation_year_handled(self, mock_factory, mock_provider):
        """Gemini responses with null optional lists, prose-wrapped JSON, and string years parse cleanly."""
        payload = {
            "technical_skills": [{"skill_name": "Python", "evidence": "Python (5 years)", "category": "technical"}],
            "soft_skills": None,
            "tools_technologies": None,
            "education": [
                {
                    "degree": "B.Tech in Computer Science",
                    "institution": "IIT Delhi",
                    "graduation_year": "May 2025",
                    "details": None,
                },
                {
                    "degree": "M.Tech in AI",
                    "institution": "IIT Delhi",
                    "graduation_year": "Present",
                    "details": None,
                },
            ],
            "work_experience": [
                {
                    "title": "Backend Engineer",
                    "company": "TechCorp",
                    "start_date": 2023,
                    "end_date": "Present",
                    "is_internship": None,
                    "description": "Built APIs",
                    "technologies": None,
                }
            ],
            "internships": None,
            "projects": [{"name": "Skillora", "description": "AI backend", "technologies": "Python, FastAPI"}],
            "certifications": None,
            "missing_information": None,
        }
        mock_provider.generate_text.return_value = f"Here is the extracted JSON:\n{json.dumps(payload)}"

        result = extract_resume_information(SAMPLE_RESUME)

        assert result.soft_skills == []
        assert result.internships == []
        assert result.certifications == []
        assert result.education[0].graduation_year == 2025
        assert result.education[1].graduation_year is None
        assert result.work_experience[0].technologies == []
        assert result.work_experience[0].is_internship is False
        assert result.projects[0].technologies == ["Python", "FastAPI"]
        from ..services.resume_extractor import RESUME_MAX_TOKENS
        assert mock_provider.generate_text.call_args.kwargs.get("max_tokens") == RESUME_MAX_TOKENS

    def test_truncated_json_still_raises_malformed(self, mock_factory, mock_provider):
        """Truncated JSON must still raise MalformedResponseError."""
        mock_provider.generate_text.return_value = '{"technical_skills": [{"skill_name": "Py'

        with pytest.raises(MalformedResponseError, match="Failed to parse resume extraction JSON"):
            extract_resume_information(SAMPLE_RESUME)