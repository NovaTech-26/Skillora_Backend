"""Tests for Skillora Day 4 skill matcher engine.

Deterministic Python-based skill matching between resume and job analysis.
All tests use mock data — no real API keys or paid API calls required.
Tests verify all three statuses: matched, partial, and missing.
"""

import pytest

from ..services.skill_matcher import (
    match_resume_to_job,
    _normalize_skill_name,
    _load_resume_skills,
    _resolve_alias,
)
from ..schemas.ai_schemas import (
    ResumeExtractionResponse,
    ResumeAnalysisResponse,
    JobAnalysisResponse,
    JobSkillEvidence,
)


# ---------------------------------------------------------------------------
# Fixtures for test data
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_resume_extraction() -> ResumeExtractionResponse:
    """Sample resume extraction output from Day 2."""
    return ResumeExtractionResponse(
        technical_skills=[
            {"skill_name": "Python", "evidence": "Expert proficiency in Python and FastAPI"},
            {"skill_name": "FastAPI", "evidence": "Built RESTful APIs with FastAPI"},
            {"skill_name": "Docker", "evidence": "Containerized applications using Docker"},
            {"skill_name": "Git", "evidence": "Version control with Git"},
            {"skill_name": "PostgreSQL", "evidence": "Database design with PostgreSQL"},
        ],
        tools_technologies=[
            {"skill_name": "AWS", "evidence": "EC2 and S3 experience"},
        ],
        soft_skills=[
            {"skill_name": "Communication", "evidence": "Team communication and presentations"},
        ],
        missing_information=["Salary expectations"],
    )


@pytest.fixture
def sample_job_analysis() -> JobAnalysisResponse:
    """Sample job analysis output from Day 3."""
    return JobAnalysisResponse(
        job_title="Senior Python Developer",
        company_summary="AI-powered career platform",
        extracted_required_skills=["Python", "Git"],
        experience_level="5+ years",
        key_responsibilities=["Design and implement backend services"],
        # Day 3 enhanced fields
        required_technical_skills=[
            JobSkillEvidence(
                skill_name="Python",
                evidence="Expert proficiency in Python",
                is_required=True,
                category="technical",
            ),
            JobSkillEvidence(
                skill_name="FastAPI",
                evidence="Experience with FastAPI framework",
                is_required=True,
                category="technical",
            ),
            JobSkillEvidence(
                skill_name="Docker",
                evidence="Containerization experience",
                is_required=True,
                category="tool",
            ),
            JobSkillEvidence(
                skill_name="Kubernetes",
                evidence="Container orchestration required",
                is_required=True,
                category="tool",
            ),
        ],
        preferred_technical_skills=[
            JobSkillEvidence(
                skill_name="GraphQL",
                evidence="Experience with APIs",
                is_required=False,
                category="technical",
            ),
        ],
        soft_skills=[
            JobSkillEvidence(
                skill_name="Communication",
                evidence="Strong communication skills",
                is_required=True,
                category="soft",
            ),
        ],
        tools_technologies=[
            JobSkillEvidence(
                skill_name="Git",
                evidence="Version control with Git",
                is_required=True,
                category="tool",
            ),
        ],
        important_qualifications=[],
        missing_information=["Salary range"],
    )


# ---------------------------------------------------------------------------
# Edge-case fixtures
# ---------------------------------------------------------------------------


# Resume with PostgreSQL (exact match via normalized name)
RESUME_POSTGRES = ResumeExtractionResponse(
    technical_skills=[
        {"skill_name": "PostgreSQL", "evidence": "Postgres DB design"},
    ],
    tools_technologies=[],
    soft_skills=[],
)

# Resume with "Postgres" (exact match)
RESUME_POSTGRES_DIRECT = ResumeExtractionResponse(
    technical_skills=[
        {"skill_name": "Postgres", "evidence": "Postgres experience"},
    ],
    tools_technologies=[],
    soft_skills=[],
)

# Resume with Docker + Redis (Docker is in SYNONYM_MAP only for postgres,
# Docker/Redis are NOT synonyms — they remain distinct)
RESUME_DOCKER_REDIS = ResumeExtractionResponse(
    technical_skills=[
        {"skill_name": "Docker", "evidence": "Docker containers"},
        {"skill_name": "Redis", "evidence": "Redis caching"},
    ],
    tools_technologies=[],
    soft_skills=[],
)

# Resume with JavaScript only (should NOT match Java)
RESUME_JAVASCRIPT = ResumeExtractionResponse(
    technical_skills=[
        {"skill_name": "JavaScript", "evidence": "JS development"},
    ],
    tools_technologies=[],
    soft_skills=[],
)

# Resume with C only (should NOT match C++ or C#)
RESUME_C = ResumeExtractionResponse(
    technical_skills=[
        {"skill_name": "C", "evidence": "C programming"},
    ],
    tools_technologies=[],
    soft_skills=[],
)

# Job requiring Java
JOB_JAVA = JobAnalysisResponse(
    required_technical_skills=[
        {
            "skill_name": "Java",
            "evidence": "Java development experience required",
            "is_required": True,
            "category": "technical",
        }
    ],
    preferred_technical_skills=[],
    soft_skills=[],
    tools_technologies=[],
    important_qualifications=[],
    missing_information=[],
)

# Job requiring C++
JOB_CPP = JobAnalysisResponse(
    required_technical_skills=[
        {
            "skill_name": "C++",
            "evidence": "C++ development experience required",
            "is_required": True,
            "category": "technical",
        }
    ],
    preferred_technical_skills=[],
    soft_skills=[],
    tools_technologies=[],
    important_qualifications=[],
    missing_information=[],
)

# Job requiring GraphQL (preferred, not in resume)
JOB_GRAPHQL = JobAnalysisResponse(
    required_technical_skills=[],
    preferred_technical_skills=[
        JobSkillEvidence(
            skill_name="GraphQL",
            evidence="GraphQL experience",
            is_required=False,
            category="technical",
        )
    ],
    soft_skills=[],
    tools_technologies=[],
    important_qualifications=[],
    missing_information=[],
)


# ---------------------------------------------------------------------------
# Tests for normalization and synonym resolution
# ---------------------------------------------------------------------------


class TestSkillNormalization:
    """Test skill name normalization preserves distinctions."""

    def test_normalize_preserves_c_distinctions(self):
        """C, C++, C# remain distinct after normalization."""
        assert _normalize_skill_name("C") == "c"
        assert _normalize_skill_name("C++") == "c++"
        assert _normalize_skill_name("C#") == "c#"

    def test_normalize_preserves_java_distinctions(self):
        """Java and JavaScript remain distinct."""
        assert _normalize_skill_name("Java") == "java"
        assert _normalize_skill_name("JavaScript") == "javascript"

    def test_normalize_preserves_react_distinctions(self):
        """React and React Native remain distinct."""
        assert _normalize_skill_name("React") == "react"
        assert _normalize_skill_name("React Native") == "react native"

    def test_normalize_collapses_whitespace(self):
        """Multiple spaces collapsed to single."""
        assert _normalize_skill_name("Python  ") == "python"
        assert _normalize_skill_name("  Python  ") == "python"
        assert _normalize_skill_name("Django  framework") == "django framework"

    def test_normalize_preserves_dots_and_hash(self):
        """Technical symbols preserved."""
        assert _normalize_skill_name(".NET") == ".net"
        assert _normalize_skill_name("Node.js") == "node.js"


class TestSynonymResolution:
    """Test conservative synonym dictionary."""

    def test_postgresql_synonym_matches(self):
        """PostgreSQL in job matches Postgres in resume via synonym."""
        from ..services.skill_matcher import _load_resume_skills, _resolve_alias

        resume = ResumeExtractionResponse(
            technical_skills=[{"skill_name": "Postgres", "evidence": "Postgres DB"}],
            tools_technologies=[],
            soft_skills=[],
        )
        resume_lookup = _load_resume_skills(resume)
        result, is_synonym = _resolve_alias("postgresql", resume_lookup)
        assert result is not None
        assert is_synonym is True  # match came from synonym map

    def test_postgres_direct_match(self):
        """Postgres in job matches Postgres in resume directly (not synonym)."""
        from ..services.skill_matcher import _load_resume_skills, _resolve_alias

        resume = ResumeExtractionResponse(
            technical_skills=[{"skill_name": "Postgres", "evidence": "Postgres experience"}],
            tools_technologies=[],
            soft_skills=[],
        )
        resume_lookup = _load_resume_skills(resume)
        result, is_synonym = _resolve_alias("postgres", resume_lookup)
        assert result is not None
        assert is_synonym is False  # exact normalized match

    def test_java_not_javascript(self):
        """Java and JavaScript are NOT mapped as synonyms."""
        from ..services.skill_matcher import _resolve_alias

        resume_lookup: Dict[str, dict] = {}
        # Neither Java nor JavaScript in resume
        result, is_synonym = _resolve_alias("java", resume_lookup)
        assert result is None
        assert is_synonym is False

        # Resume with JavaScript only
        resume_js = ResumeExtractionResponse(
            technical_skills=[{"skill_name": "JavaScript", "evidence": "JS"}],
            tools_technologies=[],
            soft_skills=[],
        )
        resume_lookup_js = _load_resume_skills(resume_js)
        result_js, is_synonym_js = _resolve_alias("javascript", resume_lookup_js)
        assert result_js is not None
        assert is_synonym_js is False  # exact match, not synonym

    def test_c_vs_cpp_not_synonyms(self):
        """C and C++ are not synonyms."""
        from ..services.skill_matcher import _resolve_alias

        resume_lookup: Dict[str, dict] = {}
        result_cpp, _ = _resolve_alias("c++", resume_lookup)
        assert result_cpp is None  # C++ in job, no C in resume

        # Resume with C only
        resume_c = ResumeExtractionResponse(
            technical_skills=[{"skill_name": "C", "evidence": "C prog"}],
            tools_technologies=[],
            soft_skills=[],
        )
        resume_lookup_c = _load_resume_skills(resume_c)
        result_c, _ = _resolve_alias("c", resume_lookup_c)
        assert result_c is not None
        result_cpp2, _ = _resolve_alias("c++", resume_lookup_c)
        assert result_cpp2 is None  # C++ does not match C


# ---------------------------------------------------------------------------
# Tests for matched, partial, missing statuses
# ---------------------------------------------------------------------------


class TestStatusMatched:
    """Test 'matched' status — exact skill with evidence."""

    def test_exact_technical_match_with_evidence(
        self, sample_resume_extraction, sample_job_analysis
    ):
        """Exact skill match with evidence produces 'matched'."""
        result = match_resume_to_job(sample_resume_extraction, sample_job_analysis)

        python_eval = next(
            e for e in result.skill_evaluations if e.skill_name == "Python"
        )
        assert python_eval.status == "matched"
        assert python_eval.evidence is not None

    def test_tool_skill_matched(self, sample_resume_extraction, sample_job_analysis):
        """Tools/technologies with evidence produce 'matched'."""
        result = match_resume_to_job(sample_resume_extraction, sample_job_analysis)

        docker_eval = next(
            e for e in result.skill_evaluations if e.skill_name == "Docker"
        )
        assert docker_eval.status == "matched"
        assert docker_eval.evidence is not None


class TestStatusPartial:
    """Test 'partial' status — synonym match with evidence but not exact skill."""

    def test_partial_synonym_match_with_evidence(self):
        """PostgreSQL job requirement + Postgres resume = 'partial' (synonym match)."""
        from ..services.skill_matcher import match_resume_to_job

        resume = ResumeExtractionResponse(
            technical_skills=[
                {"skill_name": "Postgres", "evidence": "Postgres database experience"},
            ],
            tools_technologies=[],
            soft_skills=[],
        )

        job = JobAnalysisResponse(
            job_title="DB Engineer",
            company_summary="Test",
            extracted_required_skills=[],
            experience_level="2+ years",
            key_responsibilities=[],
            required_technical_skills=[
                JobSkillEvidence(
                    skill_name="PostgreSQL",
                    evidence="PostgreSQL experience required",
                    is_required=True,
                    category="technical",
                )
            ],
            preferred_technical_skills=[],
            soft_skills=[],
            tools_technologies=[],
            important_qualifications=[],
            missing_information=[],
        )

        result = match_resume_to_job(resume, job)

        pg_eval = next(
            e for e in result.skill_evaluations if e.skill_name == "PostgreSQL"
        )
        assert pg_eval.status == "partial", (
            f"Expected 'partial' for synonym match, got '{pg_eval.status}'"
        )
        assert pg_eval.evidence is not None
        assert "Postgres" in pg_eval.explanation

    def test_partial_no_exact_but_related_evidence(self):
        """Related skill with evidence but not exact -> 'partial' (synonym match)."""
        from ..services.skill_matcher import match_resume_to_job
        resume = ResumeExtractionResponse(
            technical_skills=[{"skill_name": "PGSQL", "evidence": "PGSQL admin"}],
            tools_technologies=[],
            soft_skills=[],
        )
        job = JobAnalysisResponse(
            job_title="DBA",
            company_summary="Test",
            extracted_required_skills=[],
            experience_level="2+ years",
            key_responsibilities=[],
            required_technical_skills=[
                JobSkillEvidence(skill_name="PostgreSQL", evidence="Postgres req", is_required=True, category="technical")
            ],
            preferred_technical_skills=[],
            soft_skills=[],
            tools_technologies=[],
            important_qualifications=[],
            missing_information=[],
        )
        result = match_resume_to_job(resume, job)
        pg_eval = next(e for e in result.skill_evaluations if e.skill_name == "PostgreSQL")
        assert pg_eval.status == "partial"
        assert "PGSQL" in pg_eval.explanation

    def test_partial_not_false_positive_java_js(self):
        """Java job + JavaScript resume must NOT be 'partial' or 'matched'."""
        resume = ResumeExtractionResponse(
            technical_skills=[
                {"skill_name": "JavaScript", "evidence": "JS development experience"},
            ],
            tools_technologies=[],
            soft_skills=[],
        )

        job = JOB_JAVA

        result = match_resume_to_job(resume, job)

        java_eval = next(
            e for e in result.skill_evaluations if e.skill_name == "Java"
        )
        assert java_eval.status == "missing", (
            f"Java job + JavaScript resume should be 'missing', got '{java_eval.status}'"
        )


class TestStatusMissing:
    """Test 'missing' status — no matching skill or no evidence."""

    def test_missing_skill_not_in_resume(self, sample_resume_extraction, sample_job_analysis):
        """Skill not present in resume at all -> 'missing'."""
        result = match_resume_to_job(sample_resume_extraction, sample_job_analysis)

        graphql_eval = next(
            e for e in result.skill_evaluations if e.skill_name == "GraphQL"
        )
        assert graphql_eval.status == "missing"

    def test_missing_no_evidence_never_matched(self):
        """Skill name in resume without evidence -> 'missing', never 'matched'."""
        resume_no_evidence = ResumeExtractionResponse(
            technical_skills=[
                {"skill_name": "Python", "evidence": None},
            ],
            tools_technologies=[],
            soft_skills=[],
        )

        # Simple job with only Python requirement
        from ..schemas.ai_schemas import JobSkillEvidence as JSE
        job = JobAnalysisResponse(
            job_title="Python Developer",
            company_summary="Test",
            extracted_required_skills=[],
            experience_level="2+ years",
            key_responsibilities=[],
            required_technical_skills=[
                JSE(skill_name="Python", evidence="Python required", is_required=True, category="technical")
            ],
            preferred_technical_skills=[],
            soft_skills=[],
            tools_technologies=[],
            important_qualifications=[],
            missing_information=[],
        )

        result = match_resume_to_job(resume_no_evidence, job)

        python_eval = next(
            e for e in result.skill_evaluations if e.skill_name == "Python"
        )
        assert python_eval.status == "missing", (
            f"Python with no evidence should be 'missing', got '{python_eval.status}'"
        )

    def test_missing_java_not_javascript_false_positive(self):
        """Java job + JavaScript resume -> 'missing', not 'partial' or 'matched'."""
        resume = ResumeExtractionResponse(
            technical_skills=[
                {"skill_name": "JavaScript", "evidence": "JS dev"},
            ],
            tools_technologies=[],
            soft_skills=[],
        )

        job = JOB_JAVA

        result = match_resume_to_job(resume, job)

        java_eval = next(
            e for e in result.skill_evaluations if e.skill_name == "Java"
        )
        assert java_eval.status == "missing"

    def test_missing_c_not_cpp_or_csharp(self):
        """C job + C resume -> matched; C job + C++ resume -> missing for C requirement."""
        # C job with C resume (exact match)
        resume_c = ResumeExtractionResponse(
            technical_skills=[{"skill_name": "C", "evidence": "C programming experience"}],
            tools_technologies=[],
            soft_skills=[],
        )
        job_c = JobAnalysisResponse(
            job_title="C Developer",
            company_summary="Test",
            extracted_required_skills=[],
            experience_level="2+ years",
            key_responsibilities=[],
            required_technical_skills=[
                JobSkillEvidence(
                    skill_name="C",
                    evidence="C required",
                    is_required=True,
                    category="technical",
                )
            ],
            preferred_technical_skills=[],
            soft_skills=[],
            tools_technologies=[],
            important_qualifications=[],
            missing_information=[],
        )
        result_c = match_resume_to_job(resume_c, job_c)
        c_evals = [e for e in result_c.skill_evaluations if e.skill_name == "C"]
        assert len(c_evals) == 1
        assert c_evals[0].status == "matched"

        # C job with C++ resume (distinct skills - C requirement should be missing)
        resume_cpp = ResumeExtractionResponse(
            technical_skills=[{"skill_name": "C++", "evidence": "C++ programming"}],
            tools_technologies=[],
            soft_skills=[],
        )
        result_cpp = match_resume_to_job(resume_cpp, job_c)
        c_evals_cpp = [e for e in result_cpp.skill_evaluations if e.skill_name == "C"]
        assert len(c_evals_cpp) == 1
        assert c_evals_cpp[0].status == "missing", (
            f"C++ resume + C job should result in 'missing' for C, got '{c_evals_cpp[0].status}'"
        )


# ---------------------------------------------------------------------------
# Tests for Required vs Preferred classification
# ---------------------------------------------------------------------------


class TestRequiredPreferredClassification:
    """Test that is_required from Day 3 schema is preserved."""

    def test_required_high_priority(self, sample_resume_extraction, sample_job_analysis):
        """Required skills get 'high' priority."""
        result = match_resume_to_job(sample_resume_extraction, sample_job_analysis)

        for eval_item in result.skill_evaluations:
            if eval_item.is_required:
                assert eval_item.priority == "high", (
                    f"Required skill {eval_item.skill_name} should have high priority, got '{eval_item.priority}'"
                )

    def test_preferred_medium_priority(self, sample_resume_extraction, sample_job_analysis):
        """Preferred skills get 'medium' priority."""
        result = match_resume_to_job(sample_resume_extraction, sample_job_analysis)

        for eval_item in result.skill_evaluations:
            if not eval_item.is_required:
                assert eval_item.priority == "medium", (
                    f"Preferred skill {eval_item.skill_name} should have medium priority, got '{eval_item.priority}'"
                )


# ---------------------------------------------------------------------------
# Tests for summary counts consistency
# ---------------------------------------------------------------------------


class TestSummaryCounts:
    """Test that summary counts include matched, partial, and missing correctly."""

    def test_summary_counts_include_all_three_statuses(self):
        """Total = matched + partial + missing."""
        # Create scenario with all three statuses
        from ..schemas.ai_schemas import JobSkillEvidence as JSE

        resume_all = ResumeExtractionResponse(
            technical_skills=[
                {"skill_name": "Python", "evidence": "Python experience"},  # matched
                {"skill_name": "Postgres", "evidence": "Postgres experience"},  # partial (synonym)
            ],
            tools_technologies=[],
            soft_skills=[],
        )

        job_all = JobAnalysisResponse(
            job_title="Developer",
            company_summary="Test",
            extracted_required_skills=[],
            experience_level="2+ years",
            key_responsibilities=[],
            required_technical_skills=[
                JSE(skill_name="Python", evidence="Python required", is_required=True, category="technical"),
                JSE(skill_name="PostgreSQL", evidence="PostgreSQL required", is_required=True, category="technical"),
            ],
            preferred_technical_skills=[],
            soft_skills=[
                JSE(skill_name="Communication", evidence="Comm required", is_required=True, category="soft"),
            ],
            tools_technologies=[],
            important_qualifications=[],
            missing_information=[],
        )

        result = match_resume_to_job(resume_all, job_all)

        total = result.summary.total_job_skills
        matched = result.summary.matched_skills
        partial = result.summary.partially_matched_skills
        missing = result.summary.missing_skills

        assert matched + partial + missing == total, (
            f"Total {total} != matched {matched} + partial {partial} + missing {missing}"
        )

    def test_summary_required_preferred_breakdown(self):
        """Required and preferred counts are correctly tracked."""
        from ..schemas.ai_schemas import JobSkillEvidence as JSE

        resume_mixed = ResumeExtractionResponse(
            technical_skills=[
                {"skill_name": "Python", "evidence": "Python exp"},
                {"skill_name": "Communication", "evidence": "Comm exp"},
            ],
            tools_technologies=[],
            soft_skills=[],
        )

        job_mixed = JobAnalysisResponse(
            job_title="Developer",
            company_summary="Test",
            extracted_required_skills=[],
            experience_level="2+ years",
            key_responsibilities=[],
            required_technical_skills=[
                JSE(skill_name="Python", evidence="Python req", is_required=True, category="technical"),
            ],
            preferred_technical_skills=[
                JSE(skill_name="GraphQL", evidence="GraphQL pref", is_required=False, category="technical"),
            ],
            soft_skills=[
                JSE(skill_name="Communication", evidence="Comm req", is_required=True, category="soft"),
            ],
            tools_technologies=[],
            important_qualifications=[],
            missing_information=[],
        )

        result = match_resume_to_job(resume_mixed, job_mixed)

        # Python (required, matched) + Communication (required, matched) = 2 required matched
        assert result.summary.required_skills_matched == 2
        # GraphQL (preferred, missing) = 1 preferred missing
        assert result.summary.preferred_skills_missing == 1
        # total should be 3 (Python, GraphQL, Communication)
        assert result.summary.total_job_skills == 3

    def test_summary_no_skills_job(self):
        """Empty job requirements: total=0, all counts=0."""
        from ..schemas.ai_schemas import JobSkillEvidence as JSE

        resume_any = ResumeExtractionResponse(
            technical_skills=[
                {"skill_name": "Python", "evidence": "Python exp"},
            ],
            tools_technologies=[],
            soft_skills=[],
        )

        job_empty = JobAnalysisResponse(
            job_title="Test",
            company_summary="Test",
            extracted_required_skills=[],
            experience_level="Entry",
            key_responsibilities=[],
            required_technical_skills=[],
            preferred_technical_skills=[],
            soft_skills=[],
            tools_technologies=[],
            important_qualifications=[],
            missing_information=[],
        )

        result = match_resume_to_job(resume_any, job_empty)

        assert result.summary.total_job_skills == 0
        assert result.summary.matched_skills == 0
        assert result.summary.partially_matched_skills == 0
        assert result.summary.missing_skills == 0
        assert result.summary.required_skills_matched == 0
        assert result.summary.required_skills_missing == 0
        assert result.summary.preferred_skills_matched == 0
        assert result.summary.preferred_skills_missing == 0
        assert result.match_score == 0.0


# ---------------------------------------------------------------------------
# Integration-style tests
# ---------------------------------------------------------------------------


class TestIntegrationScenarios:
    """Full resume + job matching scenarios."""

    def test_full_python_developer(self, sample_resume_extraction, sample_job_analysis):
        """Complete Python developer matching scenario."""
        result = match_resume_to_job(sample_resume_extraction, sample_job_analysis)

        assert len(result.skill_evaluations) > 0
        assert result.match_score > 0

        # All evaluations should have required status and priority
        for eval_item in result.skill_evaluations:
            assert eval_item.is_required in (True, False)
            assert eval_item.priority in ("high", "medium", "low")
            assert eval_item.status in ("matched", "partial", "missing")

        # Summary consistency
        total = result.summary.total_job_skills
        assert result.summary.matched_skills + result.summary.partially_matched_skills + result.summary.missing_skills == total

    def test_false_positive_prevention(self):
        """Key false positives prevented: Java/JavaScript, C/C++, React/React Native."""
        # Java job + JavaScript resume
        resume_js = ResumeExtractionResponse(
            technical_skills=[{"skill_name": "JavaScript", "evidence": "JS dev"}],
            tools_technologies=[],
            soft_skills=[],
        )
        job_java = JobAnalysisResponse(
            job_title="Java Dev",
            company_summary="Test",
            extracted_required_skills=[],
            experience_level="2+ years",
            key_responsibilities=[],
            required_technical_skills=[
                JobSkillEvidence(skill_name="Java", evidence="Java req", is_required=True, category="technical")
            ],
            preferred_technical_skills=[],
            soft_skills=[],
            tools_technologies=[],
            important_qualifications=[],
            missing_information=[],
        )
        result_js_java = match_resume_to_job(resume_js, job_java)
        java_eval = next(e for e in result_js_java.skill_evaluations if e.skill_name == "Java")
        assert java_eval.status == "missing"

        # C job + C++ resume - C requirement should be missing (no false positive)
        resume_cpp = ResumeExtractionResponse(
            technical_skills=[{"skill_name": "C++", "evidence": "C++ exp"}],
            tools_technologies=[],
            soft_skills=[],
        )
        job_c = JobAnalysisResponse(
            job_title="C Developer",
            company_summary="Test",
            extracted_required_skills=[],
            experience_level="2+ years",
            key_responsibilities=[],
            required_technical_skills=[
                JobSkillEvidence(skill_name="C", evidence="C req", is_required=True, category="technical")
            ],
            preferred_technical_skills=[],
            soft_skills=[],
            tools_technologies=[],
            important_qualifications=[],
            missing_information=[],
        )
        result_cpp_c = match_resume_to_job(resume_cpp, job_c)
        c_eval = next(e for e in result_cpp_c.skill_evaluations if e.skill_name == "C")
        assert c_eval.status == "missing", (
            f"C job + C++ resume: C should be 'missing', got '{c_eval.status}'"
        )

        # React job + React Native resume (should not match via synonym)
        resume_rn = ResumeExtractionResponse(
            technical_skills=[{"skill_name": "React Native", "evidence": "RN exp"}],
            tools_technologies=[],
            soft_skills=[],
        )
        job_react = JobAnalysisResponse(
            job_title="React Developer",
            company_summary="Test",
            extracted_required_skills=[],
            experience_level="2+ years",
            key_responsibilities=[],
            required_technical_skills=[
                JobSkillEvidence(skill_name="React", evidence="React req", is_required=True, category="technical")
            ],
            preferred_technical_skills=[],
            soft_skills=[],
            tools_technologies=[],
            important_qualifications=[],
            missing_information=[],
        )
        result_rn_react = match_resume_to_job(resume_rn, job_react)
        react_eval = next(e for e in result_rn_react.skill_evaluations if e.skill_name == "React")
        # React Native is NOT a synonym of React, so React should be missing
        assert react_eval.status == "missing", (
            f"React Native resume + React job should be 'missing', got '{react_eval.status}'"
        )