"""Tests for Skillora Day 5 career readiness scoring engine.

Deterministic Python-based scoring using Day 2, 3, 4 outputs.
All tests use mock data — no real API keys or paid API calls required.
"""

import pytest
from typing import List

from ..services.career_scorer import (
    calculate_career_readiness,
    _calculate_experience_years,
    _education_meets_requirement,
    _certifications_match,
    _experience_score,
    _technical_skill_score,
    _soft_skill_score,
    _parse_date,
)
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
from ..schemas.skill_match_schemas import (
    SkillMatchResponse,
    SkillMatchItem,
    SkillMatchSummary,
)
from ..schemas.career_score_schemas import CareerScoreResponse, ScoreComponent


# ---------------------------------------------------------------------------
# Fixtures for test data
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_resume() -> ResumeExtractionResponse:
    """Sample resume extraction output from Day 2."""
    return ResumeExtractionResponse(
        technical_skills=[
            {"skill_name": "Python", "evidence": "Expert proficiency in Python and FastAPI", "category": "technical"},
            {"skill_name": "FastAPI", "evidence": "Built RESTful APIs with FastAPI", "category": "technical"},
            {"skill_name": "PostgreSQL", "evidence": "Database design with PostgreSQL", "category": "technical"},
            {"skill_name": "Docker", "evidence": "Containerized applications using Docker", "category": "tool"},
            {"skill_name": "Git", "evidence": "Version control with Git", "category": "tool"},
        ],
        tools_technologies=[
            {"skill_name": "AWS", "evidence": "EC2 and S3 experience", "category": "tool"},
        ],
        soft_skills=[
            {"skill_name": "Communication", "evidence": "Team communication and presentations", "category": "soft"},
            {"skill_name": "Problem solving", "evidence": "Reduced latency by 40%", "category": "soft"},
        ],
        education=[
            {"degree": "B.Tech in Computer Science", "institution": "IIT Delhi", "graduation_year": 2018},
        ],
        work_experience=[
            {
                "title": "Senior Software Engineer",
                "company": "TechCorp Inc.",
                "start_date": "2021-01",
                "end_date": "Present",
                "is_internship": False,
                "description": "Led team of 5 engineers building microservices platform. Reduced API latency by 40%.",
                "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes", "AWS"]
            },
            {
                "title": "Software Engineer",
                "company": "StartupXYZ",
                "start_date": "2018-06",
                "end_date": "2020-12",
                "is_internship": False,
                "description": "Built RESTful APIs for e-commerce platform.",
                "technologies": ["Python", "Django", "PostgreSQL", "Redis", "Docker"]
            }
        ],
        internships=[
            {
                "title": "Software Engineering Intern",
                "company": "Google",
                "start_date": "2017-06",
                "end_date": "2017-08",
                "is_internship": True,
                "description": "Built automated code review bot using Python.",
                "technologies": ["Python", "Go", "Bazel"]
            }
        ],
        projects=[],
        certifications=[
            {"name": "AWS Certified Solutions Architect - Associate", "issuer": "AWS", "date_obtained": "2022"},
        ],
        missing_information=["Salary expectations"],
    )


@pytest.fixture
def sample_job() -> JobAnalysisResponse:
    """Sample job analysis output from Day 3."""
    return JobAnalysisResponse(
        job_title="Senior Python Developer",
        company_summary="AI-powered career platform",
        extracted_required_skills=["Python", "Git"],
        experience_level="5+ years",
        key_responsibilities=["Design and implement backend services"],
        required_technical_skills=[
            JobSkillEvidence(skill_name="Python", evidence="Expert proficiency in Python", is_required=True, category="technical"),
            JobSkillEvidence(skill_name="FastAPI", evidence="Experience with FastAPI framework", is_required=True, category="technical"),
            JobSkillEvidence(skill_name="Docker", evidence="Containerization experience", is_required=True, category="tool"),
            JobSkillEvidence(skill_name="Kubernetes", evidence="Container orchestration required", is_required=True, category="tool"),
        ],
        preferred_technical_skills=[
            JobSkillEvidence(skill_name="GraphQL", evidence="Experience with APIs", is_required=False, category="technical"),
        ],
        soft_skills=[
            JobSkillEvidence(skill_name="Communication", evidence="Strong communication skills", is_required=True, category="soft"),
        ],
        education_requirements=[
            JobEducationRequirement(degree="Bachelor's degree in Computer Science or related field", is_required=True, field_of_study="Computer Science", evidence="Bachelor's degree required"),
        ],
        experience_requirements=[
            JobExperienceRequirement(years_required=5, is_required=True, description="5+ years professional experience", evidence="5+ years required"),
        ],
        responsibilities=[],
        tools_technologies=[
            JobSkillEvidence(skill_name="Git", evidence="Version control with Git", is_required=True, category="tool"),
        ],
        important_qualifications=[
            JobQualification(name="AWS Certified Solutions Architect", is_required=False, evidence="AWS certification preferred"),
        ],
        missing_information=["Salary range"],
    )


@pytest.fixture
def sample_skill_match(sample_resume, sample_job) -> SkillMatchResponse:
    """Sample skill match output from Day 4."""
    from ..services.skill_matcher import match_resume_to_job
    return match_resume_to_job(sample_resume, sample_job)


# ---------------------------------------------------------------------------
# Tests for helper functions
# ---------------------------------------------------------------------------

class TestParseDate:
    def test_parse_ym(self):
        assert _parse_date("2021-01").year == 2021
        assert _parse_date("2021-01").month == 1

    def test_parse_y(self):
        assert _parse_date("2018").year == 2018
        assert _parse_date("2018").month == 1

    def test_parse_present(self):
        dt = _parse_date("Present")
        assert dt is not None
        assert dt.year == datetime.now().year

    def test_parse_none(self):
        assert _parse_date(None) is None
        assert _parse_date("") is None
        assert _parse_date("invalid") is None


class TestCalculateExperienceYears:
    def test_full_time_only(self):
        experiences = [
            ExperienceEntry(title="SE", company="A", start_date="2020-01", end_date="2022-01", is_internship=False),
            ExperienceEntry(title="Intern", company="B", start_date="2019-06", end_date="2019-08", is_internship=True),
        ]
        assert _calculate_experience_years(experiences) == 2.0

    def test_multiple_roles(self):
        experiences = [
            ExperienceEntry(title="SE", company="A", start_date="2021-01", end_date="Present", is_internship=False),
            ExperienceEntry(title="SE", company="B", start_date="2018-06", end_date="2020-12", is_internship=False),
        ]
        years = _calculate_experience_years(experiences)
        assert years >= 4.0  # ~2.5 + ~2.5 = ~5

    def test_empty_list(self):
        assert _calculate_experience_years([]) == 0.0


class TestEducationMeetsRequirement:
    def test_meets_bachelor_requirement(self):
        resume_edu = [EducationEntry(degree="B.Tech in Computer Science")]
        job_reqs = [JobEducationRequirement(degree="Bachelor's degree in Computer Science", is_required=True)]
        score, details = _education_meets_requirement(resume_edu, job_reqs)
        assert score == 100.0
        assert any("Meets" in d for d in details)

    def test_below_requirement(self):
        resume_edu = [EducationEntry(degree="Associate Degree in CS")]
        job_reqs = [JobEducationRequirement(degree="Bachelor's degree in Computer Science", is_required=True)]
        score, details = _education_meets_requirement(resume_edu, job_reqs)
        assert score == 0.0
        assert any("Below" in d for d in details)

    def test_no_requirements(self):
        score, details = _education_meets_requirement([], [])
        assert score == 100.0

    def test_multiple_requirements(self):
        resume_edu = [EducationEntry(degree="Master of Science in CS")]
        job_reqs = [
            JobEducationRequirement(degree="Bachelor's in CS", is_required=True),
            JobEducationRequirement(degree="Master's in CS", is_required=False),
        ]
        score, details = _education_meets_requirement(resume_edu, job_reqs)
        assert score == 100.0  # Both met


class TestCertificationsMatch:
    def test_has_certification(self):
        resume_certs = [CertificationEntry(name="AWS Certified Solutions Architect", issuer="AWS")]
        job_quals = [JobQualification(name="AWS Certified Solutions Architect", is_required=True)]
        score, details = _certifications_match(resume_certs, job_quals)
        assert score == 100.0
        assert any("Has" in d for d in details)

    def test_missing_certification(self):
        resume_certs = [CertificationEntry(name="Google Cloud Certified")]
        job_quals = [JobQualification(name="AWS Certified Solutions Architect", is_required=True)]
        score, details = _certifications_match(resume_certs, job_quals)
        assert score == 0.0
        assert any("Missing" in d for d in details)

    def test_no_requirements(self):
        score, details = _certifications_match([], [])
        assert score == 100.0


class TestExperienceScore:
    def test_exceeds_requirement(self):
        resume = ResumeExtractionResponse(
            work_experience=[
                ExperienceEntry(title="SE", company="A", start_date="2018-01", end_date="Present", is_internship=False),
            ]
        )
        job = JobAnalysisResponse(
            experience_requirements=[JobExperienceRequirement(years_required=3, is_required=True)]
        )
        score, details = _experience_score(resume, job)
        assert score >= 85.0
        assert any("Meets required" in d or "Exceeds" in d for d in details)

    def test_below_requirement(self):
        resume = ResumeExtractionResponse(
            work_experience=[
                ExperienceEntry(title="SE", company="A", start_date="2022-01", end_date="Present", is_internship=False),
            ]
        )
        job = JobAnalysisResponse(
            experience_requirements=[JobExperienceRequirement(years_required=5, is_required=True)]
        )
        score, details = _experience_score(resume, job)
        assert score < 70
        assert any("Below" in d or "Close" in d for d in details)

    def test_no_requirements_senior(self):
        resume = ResumeExtractionResponse(
            work_experience=[
                ExperienceEntry(title="SE", company="A", start_date="2018-01", end_date="Present", is_internship=False),
            ]
        )
        job = JobAnalysisResponse(experience_requirements=[])
        score, details = _experience_score(resume, job)
        assert score == 100.0

    def test_no_requirements_junior(self):
        resume = ResumeExtractionResponse(
            work_experience=[
                ExperienceEntry(title="SE", company="A", start_date="2023-01", end_date="Present", is_internship=False),
            ]
        )
        job = JobAnalysisResponse(experience_requirements=[])
        score, details = _experience_score(resume, job)
        assert score == 60.0  # 1+ years = junior level


class TestTechnicalSkillScore:
    def test_perfect_match(self):
        skill_match = SkillMatchResponse(
            match_score=100.0,
            skill_evaluations=[
                SkillMatchItem(skill_name="Python", status="matched", priority="high", evidence="exp", explanation="", is_required=True, category="technical"),
                SkillMatchItem(skill_name="Docker", status="matched", priority="high", evidence="exp", explanation="", is_required=True, category="tool"),
            ],
            summary=SkillMatchSummary(
                total_job_skills=2,
                matched_skills=2,
                partially_matched_skills=0,
                missing_skills=0,
                required_skills_matched=2,
                required_skills_missing=0,
                preferred_skills_matched=0,
                preferred_skills_missing=0,
            ),
            strengths=[],
            weaknesses=[],
            recommendations=[],
        )
        score, details = _technical_skill_score(skill_match)
        assert score == 100.0

    def test_partial_match(self):
        skill_match = SkillMatchResponse(
            match_score=50.0,
            skill_evaluations=[
                SkillMatchItem(skill_name="Python", status="matched", priority="high", evidence="exp", explanation="", is_required=True, category="technical"),
                SkillMatchItem(skill_name="Kubernetes", status="missing", priority="high", evidence=None, explanation="", is_required=True, category="tool"),
                SkillMatchItem(skill_name="GraphQL", status="missing", priority="medium", evidence=None, explanation="", is_required=False, category="technical"),
            ],
            summary=SkillMatchSummary(
                total_job_skills=3,
                matched_skills=1,
                partially_matched_skills=0,
                missing_skills=2,
                required_skills_matched=1,
                required_skills_missing=1,
                preferred_skills_matched=0,
                preferred_skills_missing=1,
            ),
            strengths=[],
            weaknesses=[],
            recommendations=[],
        )
        score, details = _technical_skill_score(skill_match)
        # Required: 1/2 = 50%, Preferred: 0/1 = 0%, weighted: (50*2*2 + 0*1) / (2*2 + 1) = 200/5 = 40
        assert score == 40.0

    def test_no_requirements(self):
        skill_match = SkillMatchResponse(
            match_score=0.0,
            skill_evaluations=[],
            summary=SkillMatchSummary(
                total_job_skills=0,
                matched_skills=0,
                partially_matched_skills=0,
                missing_skills=0,
                required_skills_matched=0,
                required_skills_missing=0,
                preferred_skills_matched=0,
                preferred_skills_missing=0,
            ),
            strengths=[],
            weaknesses=[],
            recommendations=[],
        )
        score, details = _technical_skill_score(skill_match)
        assert score == 100.0


class TestSoftSkillScore:
    def test_with_matches(self):
        skill_match = SkillMatchResponse(
            match_score=100.0,
            skill_evaluations=[
                SkillMatchItem(skill_name="Communication", status="matched", priority="high", evidence="exp", explanation="", is_required=True, category="soft"),
                SkillMatchItem(skill_name="Leadership", status="missing", priority="high", evidence=None, explanation="", is_required=True, category="soft"),
            ],
            summary=SkillMatchSummary(total_job_skills=2, matched_skills=1, partially_matched_skills=0, missing_skills=1,
                                     required_skills_matched=1, required_skills_missing=1, preferred_skills_matched=0, preferred_skills_missing=0),
            strengths=[], weaknesses=[], recommendations=[],
        )
        resume = ResumeExtractionResponse(soft_skills=[])
        score, details = _soft_skill_score(skill_match, resume)
        assert score == 50.0  # 1/2 matched

    def test_no_job_soft_skills_fallback(self):
        skill_match = SkillMatchResponse(
            match_score=0.0,
            skill_evaluations=[],
            summary=SkillMatchSummary(total_job_skills=0, matched_skills=0, partially_matched_skills=0, missing_skills=0,
                                     required_skills_matched=0, required_skills_missing=0, preferred_skills_matched=0, preferred_skills_missing=0),
            strengths=[], weaknesses=[], recommendations=[],
        )
        resume = ResumeExtractionResponse(
            soft_skills=[{"skill_name": "Communication", "evidence": "Team lead", "category": "soft"}]
        )
        score, details = _soft_skill_score(skill_match, resume)
        assert score == 70.0

    def test_no_evidence_anywhere(self):
        skill_match = SkillMatchResponse(
            match_score=0.0,
            skill_evaluations=[],
            summary=SkillMatchSummary(total_job_skills=0, matched_skills=0, partially_matched_skills=0, missing_skills=0,
                                     required_skills_matched=0, required_skills_missing=0, preferred_skills_matched=0, preferred_skills_missing=0),
            strengths=[], weaknesses=[], recommendations=[],
        )
        resume = ResumeExtractionResponse(soft_skills=[])
        score, details = _soft_skill_score(skill_match, resume)
        assert score == 50.0


# ---------------------------------------------------------------------------
# Integration tests for calculate_career_readiness
# ---------------------------------------------------------------------------

class TestCalculateCareerReadiness:
    """Integration tests using full Day 2-4 outputs."""

    def test_returns_valid_response(self, sample_resume, sample_job, sample_skill_match):
        result = calculate_career_readiness(sample_resume, sample_job, sample_skill_match)

        assert isinstance(result, CareerScoreResponse)
        assert 0.0 <= result.overall_score <= 100.0
        assert 0.0 <= result.technical_skill_score <= 100.0
        assert 0.0 <= result.qualification_score <= 100.0
        assert 0.0 <= result.experience_score <= 100.0
        assert len(result.components) == 4
        assert result.disclaimer is not None
        assert "does not guarantee employment" in result.disclaimer.lower()
        assert result.evaluation_method is not None

    def test_deterministic_repeated_calls(self, sample_resume, sample_job, sample_skill_match):
        """Same inputs must produce identical outputs."""
        result1 = calculate_career_readiness(sample_resume, sample_job, sample_skill_match)
        result2 = calculate_career_readiness(sample_resume, sample_job, sample_skill_match)

        assert result1.overall_score == result2.overall_score
        assert result1.technical_skill_score == result2.technical_skill_score
        assert result1.qualification_score == result2.qualification_score
        assert result1.experience_score == result2.experience_score
        assert result1.strengths == result2.strengths
        assert result1.weaknesses == result2.weaknesses
        assert result1.improvement_suggestions == result2.improvement_suggestions

    def test_score_boundaries(self, sample_resume, sample_job, sample_skill_match):
        """Overall score must be within 0-100."""
        result = calculate_career_readiness(sample_resume, sample_job, sample_skill_match)
        assert 0.0 <= result.overall_score <= 100.0
        assert 0.0 <= result.technical_skill_score <= 100.0
        assert 0.0 <= result.qualification_score <= 100.0
        assert 0.0 <= result.experience_score <= 100.0

    def test_component_weights_documented(self, sample_resume, sample_job, sample_skill_match):
        """Component weights match documented constants."""
        result = calculate_career_readiness(sample_resume, sample_job, sample_skill_match)

        weights = [c.weight for c in result.components]
        assert abs(sum(weights) - 1.0) < 1e-9

        # Check expected weights
        tech_comp = next(c for c in result.components if c.name == "Technical Skills")
        exp_comp = next(c for c in result.components if c.name == "Experience")
        qual_comp = next(c for c in result.components if c.name == "Qualifications")
        soft_comp = next(c for c in result.components if c.name == "Soft Skills")

        assert tech_comp.weight == 0.40
        assert exp_comp.weight == 0.30
        assert qual_comp.weight == 0.20
        assert soft_comp.weight == 0.10

    def test_explanations_present(self, sample_resume, sample_job, sample_skill_match):
        """Each component must have explanation and details."""
        result = calculate_career_readiness(sample_resume, sample_job, sample_skill_match)

        for comp in result.components:
            assert comp.explanation is not None
            assert len(comp.explanation) > 0
            assert isinstance(comp.details, list)

    def test_missing_evidence_not_zero(self, sample_job):
        """Missing evidence should be treated as gap, not zero score."""
        # Resume with skills but NO evidence
        resume_no_evidence = ResumeExtractionResponse(
            technical_skills=[
                {"skill_name": "Python", "evidence": None},
                {"skill_name": "FastAPI", "evidence": None},
            ],
            tools_technologies=[],
            soft_skills=[],
            education=[EducationEntry(degree="B.Tech in CS")],
            work_experience=[
                ExperienceEntry(title="SE", company="A", start_date="2020-01", end_date="Present", is_internship=False)
            ],
            certifications=[],
        )

        # Create skill match where skills are missing due to no evidence
        skill_match = SkillMatchResponse(
            match_score=0.0,
            skill_evaluations=[
                SkillMatchItem(skill_name="Python", status="missing", priority="high", evidence=None,
                              explanation="Skill Python mentioned but without supporting evidence",
                              is_required=True, category="technical"),
                SkillMatchItem(skill_name="FastAPI", status="missing", priority="high", evidence=None,
                              explanation="Skill FastAPI mentioned but without supporting evidence",
                              is_required=True, category="technical"),
            ],
            summary=SkillMatchSummary(total_job_skills=2, matched_skills=0, partially_matched_skills=0, missing_skills=2,
                                     required_skills_matched=0, required_skills_missing=2, preferred_skills_matched=0, preferred_skills_missing=0),
            strengths=[], weaknesses=["Python", "FastAPI"], recommendations=["Add evidence"],
        )

        result = calculate_career_readiness(resume_no_evidence, sample_job, skill_match)

        # Technical score should be low but not zero (experience/qualifications still count)
        assert result.technical_skill_score < 50
        assert result.overall_score > 0  # Other components contribute

    def test_strengths_weaknesses_populated(self, sample_resume, sample_job, sample_skill_match):
        """Strengths and weaknesses should be non-empty for realistic data."""
        result = calculate_career_readiness(sample_resume, sample_job, sample_skill_match)

        assert len(result.strengths) > 0
        assert len(result.weaknesses) > 0
        assert len(result.improvement_suggestions) > 0

    def test_weaknesses_include_missing_required_skills(self, sample_resume, sample_job, sample_skill_match):
        """Missing required skills from skill match should appear in weaknesses."""
        result = calculate_career_readiness(sample_resume, sample_job, sample_skill_match)

        # Kubernetes is required but missing in sample
        assert any("Kubernetes" in w for w in result.weaknesses)

    def test_improvement_suggestions_actionable(self, sample_resume, sample_job, sample_skill_match):
        """Suggestions should be specific and actionable."""
        result = calculate_career_readiness(sample_resume, sample_job, sample_skill_match)

        for suggestion in result.improvement_suggestions:
            assert len(suggestion) > 10  # Not trivial
            # Should contain actionable keywords
            assert any(kw in suggestion.lower() for kw in ["learn", "gain", "obtain", "add", "develop", "prioritize", "consider"])

    def test_high_match_candidate(self):
        """Candidate exceeding requirements should score high."""
        resume = ResumeExtractionResponse(
            technical_skills=[
                {"skill_name": "Python", "evidence": "Expert", "category": "technical"},
                {"skill_name": "FastAPI", "evidence": "Expert", "category": "technical"},
                {"skill_name": "Docker", "evidence": "Expert", "category": "tool"},
                {"skill_name": "Kubernetes", "evidence": "Expert", "category": "tool"},
                {"skill_name": "GraphQL", "evidence": "Experience", "category": "technical"},
            ],
            tools_technologies=[{"skill_name": "AWS", "evidence": "Expert", "category": "tool"}],
            soft_skills=[{"skill_name": "Communication", "evidence": "Lead", "category": "soft"}],
            education=[EducationEntry(degree="Master of Science in Computer Science", graduation_year=2020)],
            work_experience=[
                ExperienceEntry(title="Senior SE", company="A", start_date="2018-01", end_date="Present", is_internship=False)
            ],
            certifications=[CertificationEntry(name="AWS Certified Solutions Architect", issuer="AWS")],
        )
        job = JobAnalysisResponse(
            job_title="Senior Python Developer",
            required_technical_skills=[
                JobSkillEvidence(skill_name="Python", evidence="req", is_required=True, category="technical"),
                JobSkillEvidence(skill_name="FastAPI", evidence="req", is_required=True, category="technical"),
            ],
            preferred_technical_skills=[
                JobSkillEvidence(skill_name="GraphQL", evidence="pref", is_required=False, category="technical"),
            ],
            soft_skills=[
                JobSkillEvidence(skill_name="Communication", evidence="req", is_required=True, category="soft"),
            ],
            education_requirements=[
                JobEducationRequirement(degree="Bachelor's in CS", is_required=True)
            ],
            experience_requirements=[
                JobExperienceRequirement(years_required=3, is_required=True)
            ],
            tools_technologies=[],
            important_qualifications=[
                JobQualification(name="AWS Certified Solutions Architect", is_required=False)
            ],
        )

        skill_match = SkillMatchResponse(
            match_score=100.0,
            skill_evaluations=[
                SkillMatchItem(skill_name="Python", status="matched", priority="high", evidence="Expert", explanation="", is_required=True, category="technical"),
                SkillMatchItem(skill_name="FastAPI", status="matched", priority="high", evidence="Expert", explanation="", is_required=True, category="technical"),
                SkillMatchItem(skill_name="GraphQL", status="matched", priority="medium", evidence="Experience", explanation="", is_required=False, category="technical"),
                SkillMatchItem(skill_name="Communication", status="matched", priority="high", evidence="Lead", explanation="", is_required=True, category="soft"),
            ],
            summary=SkillMatchSummary(total_job_skills=4, matched_skills=4, partially_matched_skills=0, missing_skills=0,
                                     required_skills_matched=3, required_skills_missing=0, preferred_skills_matched=1, preferred_skills_missing=0),
            strengths=["Python", "FastAPI", "GraphQL", "Communication"],
            weaknesses=[], recommendations=[],
        )

        result = calculate_career_readiness(resume, job, skill_match)
        assert result.overall_score >= 90.0

    def test_low_match_candidate(self):
        """Candidate missing most requirements should score low."""
        resume = ResumeExtractionResponse(
            technical_skills=[{"skill_name": "Java", "evidence": "Basic", "category": "technical"}],
            tools_technologies=[],
            soft_skills=[],
            education=[EducationEntry(degree="High School Diploma")],
            work_experience=[
                ExperienceEntry(title="Intern", company="A", start_date="2023-06", end_date="2023-08", is_internship=True)
            ],
            certifications=[],
        )
        job = JobAnalysisResponse(
            job_title="Senior Python Developer",
            required_technical_skills=[
                JobSkillEvidence(skill_name="Python", evidence="req", is_required=True, category="technical"),
                JobSkillEvidence(skill_name="FastAPI", evidence="req", is_required=True, category="technical"),
                JobSkillEvidence(skill_name="Docker", evidence="req", is_required=True, category="tool"),
            ],
            preferred_technical_skills=[],
            soft_skills=[
                JobSkillEvidence(skill_name="Communication", evidence="req", is_required=True, category="soft"),
            ],
            education_requirements=[
                JobEducationRequirement(degree="Bachelor's in CS", is_required=True)
            ],
            experience_requirements=[
                JobExperienceRequirement(years_required=5, is_required=True)
            ],
            tools_technologies=[],
            important_qualifications=[],
        )

        skill_match = SkillMatchResponse(
            match_score=0.0,
            skill_evaluations=[
                SkillMatchItem(skill_name="Python", status="missing", priority="high", evidence=None, explanation="", is_required=True, category="technical"),
                SkillMatchItem(skill_name="FastAPI", status="missing", priority="high", evidence=None, explanation="", is_required=True, category="technical"),
                SkillMatchItem(skill_name="Docker", status="missing", priority="high", evidence=None, explanation="", is_required=True, category="tool"),
                SkillMatchItem(skill_name="Communication", status="missing", priority="high", evidence=None, explanation="", is_required=True, category="soft"),
            ],
            summary=SkillMatchSummary(total_job_skills=4, matched_skills=0, partially_matched_skills=0, missing_skills=4,
                                     required_skills_matched=0, required_skills_missing=4, preferred_skills_matched=0, preferred_skills_missing=0),
            strengths=[], weaknesses=["Python", "FastAPI", "Docker", "Communication"],
            recommendations=["Learn Python, FastAPI, Docker"],
        )

        result = calculate_career_readiness(resume, job, skill_match)
        assert result.overall_score <= 40.0


# Need to import datetime for the test
from datetime import datetime