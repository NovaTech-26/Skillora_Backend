"""Tests for Skillora Day 6 Interview Practice Service.

Tests use mocked provider responses - no real API keys or paid API calls required.
"""

import os
import pytest
from unittest.mock import patch, MagicMock
import json

from ..services.interview_service import (
    RUBRIC_WEIGHTS,
    _build_evaluation_prompt,
    generate_interview_questions,
    evaluate_interview_answer,
)
from ..schemas.day6_schemas import (
    InterviewQuestionsRequest,
    InterviewQuestionsResponse,
    InterviewQuestion,
    InterviewEvaluationRequest,
    InterviewEvaluationResponse,
)


class TestInterviewQuestionGeneration:
    """Test interview question generation with mocked provider."""

    @pytest.fixture
    def mock_questions_response(self):
        """Mock LLM response for question generation."""
        return {
            "questions": [
                {
                    "question_id": 1,
                    "question": "Describe how you would design a scalable rate limiter for a high-traffic API.",
                    "category": "Technical",
                    "difficulty": "Hard",
                    "expected_answer_points": [
                        "Token bucket or sliding window algorithm",
                        "Distributed implementation with Redis",
                        "Handling race conditions",
                        "Monitoring and alerting"
                    ],
                    "skill_tags": ["System Design", "Redis", "Distributed Systems"],
                    "follow_up_hints": [
                        "How would you handle multi-region deployments?",
                        "What about rate limit fairness?"
                    ]
                },
                {
                    "question_id": 2,
                    "question": "Tell me about a time you had to debug a production issue under pressure.",
                    "category": "Behavioral",
                    "difficulty": "Medium",
                    "expected_answer_points": [
                        "STAR method structure",
                        "Root cause identification",
                        "Communication with stakeholders",
                        "Preventive measures implemented"
                    ],
                    "skill_tags": ["Debugging", "Communication", "Incident Response"],
                    "follow_up_hints": [
                        "What would you do differently next time?",
                        "How did you prioritize during the incident?"
                    ]
                },
                {
                    "question_id": 3,
                    "question": "How would you handle a situation where a team member consistently misses deadlines?",
                    "category": "Situational",
                    "difficulty": "Medium",
                    "expected_answer_points": [
                        "Private conversation approach",
                        "Root cause analysis",
                        "Support and resources offered",
                        "Clear expectations and follow-up"
                    ],
                    "skill_tags": ["Leadership", "Team Management", "Communication"],
                    "follow_up_hints": [
                        "What if the issue persists after coaching?",
                        "How do you balance empathy with accountability?"
                    ]
                }
            ]
        }

    @pytest.fixture
    def sample_request(self):
        return InterviewQuestionsRequest(
            job_title="Senior Backend Engineer",
            job_description="We are looking for a Senior Backend Engineer with 5+ years experience in Python, FastAPI, PostgreSQL, Docker, and Kubernetes. Experience with GraphQL and Redis is a plus. Responsibilities include designing scalable APIs, optimizing database performance, and mentoring junior engineers.",
            candidate_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
            missing_skills=["Kubernetes", "GraphQL", "Redis"],
            num_questions=5,
            categories=["Technical", "Behavioral", "Situational"],
            provider_override="gemini"
        )

    def test_generate_questions_returns_valid_response(self, mock_questions_response, sample_request):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_questions_response)):
                result = generate_interview_questions(sample_request)

        assert isinstance(result, InterviewQuestionsResponse)
        assert result.job_title == "Senior Backend Engineer"
        assert result.total_questions == 3
        assert len(result.questions) == 3
        assert "Technical" in result.categories_covered
        assert "Behavioral" in result.categories_covered
        assert "Situational" in result.categories_covered
        assert result.disclaimer is not None

    def test_question_structure_valid(self, mock_questions_response, sample_request):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_questions_response)):
                result = generate_interview_questions(sample_request)

        for q in result.questions:
            assert isinstance(q, InterviewQuestion)
            assert q.question_id >= 1
            assert len(q.question) > 10
            assert q.category in ["Technical", "Behavioral", "Situational"]
            assert q.difficulty in ["Easy", "Medium", "Hard"]
            assert isinstance(q.expected_answer_points, list)
            assert isinstance(q.skill_tags, list)
            assert isinstance(q.follow_up_hints, list)

    def test_expected_answer_points_present(self, mock_questions_response, sample_request):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_questions_response)):
                result = generate_interview_questions(sample_request)

        for q in result.questions:
            assert len(q.expected_answer_points) > 0
            # Each point should be non-empty
            for point in q.expected_answer_points:
                assert len(point) > 5

    def test_difficulty_distribution_respected(self, sample_request):
        """Test that difficulty mix is respected when provided."""
        request = InterviewQuestionsRequest(
            job_title="Test Role",
            job_description="Test description",
            num_questions=5,
            difficulty_mix={"Easy": 2, "Medium": 2, "Hard": 1},
        )

        mock_response = {
            "questions": [
                {"question_id": i+1, "question": f"Q{i+1}", "category": "Technical",
                 "difficulty": ["Easy", "Easy", "Medium", "Medium", "Hard"][i],
                 "expected_answer_points": [], "skill_tags": [], "follow_up_hints": []}
                for i in range(5)
            ]
        }

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_response)):
                result = generate_interview_questions(request)

        difficulties = [q.difficulty for q in result.questions]
        assert difficulties.count("Easy") == 2
        assert difficulties.count("Medium") == 2
        assert difficulties.count("Hard") == 1

    def test_category_filtering(self, sample_request):
        """Test that only requested categories are included."""
        request = InterviewQuestionsRequest(
            job_title="Test Role",
            job_description="Test description",
            num_questions=3,
            categories=["Technical"],  # Only Technical
        )

        mock_response = {
            "questions": [
                {"question_id": 1, "question": "Technical Q1", "category": "Technical", "difficulty": "Medium", "expected_answer_points": [], "skill_tags": [], "follow_up_hints": []},
                {"question_id": 2, "question": "Technical Q2", "category": "Technical", "difficulty": "Medium", "expected_answer_points": [], "skill_tags": [], "follow_up_hints": []},
                {"question_id": 3, "question": "Technical Q3", "category": "Technical", "difficulty": "Medium", "expected_answer_points": [], "skill_tags": [], "follow_up_hints": []},
            ]
        }

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_response)):
                result = generate_interview_questions(request)

        assert all(q.category == "Technical" for q in result.questions)

    def test_skill_tags_include_missing_skills(self, mock_questions_response, sample_request):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_questions_response)):
                result = generate_interview_questions(sample_request)

        all_tags = [tag for q in result.questions for tag in q.skill_tags]
        # Should reference missing skills
        assert any("Kubernetes" in tag or "GraphQL" in tag or "Redis" in tag for tag in all_tags)


class TestInterviewAnswerEvaluation:
    """Test interview answer evaluation with mocked provider."""

    @pytest.fixture
    def mock_evaluation_response(self):
        """Mock LLM response for answer evaluation."""
        return {
            "score": 72.5,
            "feedback": "Good understanding of rate limiting concepts but missed key distributed systems considerations.",
            "strengths": [
                "Correctly identified token bucket algorithm",
                "Mentioned Redis for storage",
                "Clear explanation of basic mechanism"
            ],
            "missing_concepts": [
                "Distributed rate limiting with Redis cluster",
                "Race condition handling with Lua scripts",
                "Monitoring and alerting strategy"
            ],
            "improvement_suggestions": [
                "Study Redis Lua scripting for atomic operations",
                "Review distributed rate limiting patterns (sliding window log)",
                "Practice system design with scalability constraints"
            ]
        }

    @pytest.fixture
    def sample_evaluation_request(self):
        return InterviewEvaluationRequest(
            question="Describe how you would design a scalable rate limiter for a high-traffic API.",
            candidate_answer="I would use a token bucket algorithm with Redis. Each user gets a bucket with tokens that refill over time. When a request comes in, we check if there are tokens available. If yes, allow and decrement. If no, reject. This is simple and works well.",
            job_title="Senior Backend Engineer",
            expected_answer_points=[
                "Token bucket or sliding window algorithm",
                "Distributed implementation with Redis",
                "Handling race conditions",
                "Monitoring and alerting"
            ],
            category="Technical",
            provider_override="gemini"
        )

    def test_evaluate_returns_valid_response(self, mock_evaluation_response, sample_evaluation_request):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_evaluation_response)):
                result = evaluate_interview_answer(sample_evaluation_request)

        assert isinstance(result, InterviewEvaluationResponse)
        assert 0.0 <= result.score <= 100.0
        assert len(result.feedback) > 10
        assert isinstance(result.strengths, list)
        assert isinstance(result.missing_concepts, list)
        assert isinstance(result.improvement_suggestions, list)
        assert result.disclaimer is not None
        assert "AI estimate" in result.disclaimer

    def test_score_bounds_enforced(self, sample_evaluation_request):
        """Test that score is clamped to 0-100 range."""
        mock_response_high = {"score": 150.0, "feedback": "test", "strengths": [], "missing_concepts": [], "improvement_suggestions": []}
        mock_response_low = {"score": -50.0, "feedback": "test", "strengths": [], "missing_concepts": [], "improvement_suggestions": []}

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_response_high)):
                result = evaluate_interview_answer(sample_evaluation_request)
            assert result.score == 100.0

            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_response_low)):
                result = evaluate_interview_answer(sample_evaluation_request)
            assert result.score == 0.0

    def test_missing_concepts_reference_expected_points(self, mock_evaluation_response, sample_evaluation_request):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_evaluation_response)):
                result = evaluate_interview_answer(sample_evaluation_request)

        # Missing concepts should relate to expected points
        assert len(result.missing_concepts) > 0
        for concept in result.missing_concepts:
            assert len(concept) > 5

    def test_improvement_suggestions_actionable(self, mock_evaluation_response, sample_evaluation_request):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_evaluation_response)):
                result = evaluate_interview_answer(sample_evaluation_request)

        assert len(result.improvement_suggestions) > 0
        for sugg in result.improvement_suggestions:
            assert len(sugg) > 10
            # Should contain actionable language
            assert any(kw in sugg.lower() for kw in ["study", "review", "practice", "learn", "implement", "read"])

    def test_behavioral_category_evaluation(self, sample_evaluation_request):
        """Test evaluation works for behavioral questions."""
        behavioral_request = InterviewEvaluationRequest(
            question="Tell me about a time you had to debug a production issue under pressure.",
            candidate_answer="We had a memory leak in production. I used profiling tools to identify the issue, found it was a connection pool not being closed. I fixed it and added monitoring.",
            job_title="Senior Backend Engineer",
            expected_answer_points=[
                "STAR method structure",
                "Root cause identification",
                "Communication with stakeholders",
                "Preventive measures implemented"
            ],
            category="Behavioral",
            provider_override="gemini"
        )

        mock_response = {
            "score": 65.0,
            "feedback": "Good technical resolution but lacked STAR structure and stakeholder communication details.",
            "strengths": ["Identified root cause", "Implemented fix and monitoring"],
            "missing_concepts": ["STAR method structure", "Stakeholder communication during incident", "Post-mortem process"],
            "improvement_suggestions": ["Practice STAR method for behavioral questions", "Include communication steps in incident responses", "Document post-mortem process"]
        }

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_response)):
                result = evaluate_interview_answer(behavioral_request)

        assert result.score == 65.0
        assert "STAR" in " ".join(result.missing_concepts)


class TestInterviewSchemaValidation:
    """Test schema validation for interview models."""

    def test_interview_question_validation(self):
        q = InterviewQuestion(
            question_id=1,
            question="Test question?",
            category="Technical",
            difficulty="Medium",
            expected_answer_points=["Point 1"],
            skill_tags=["Skill1"],
            follow_up_hints=["Hint 1"]
        )
        assert q.category == "Technical"
        assert q.difficulty == "Medium"

    def test_interview_question_defaults(self):
        q = InterviewQuestion(
            question_id=1,
            question="Test question?",
            category="Behavioral",
        )
        assert q.difficulty == "Medium"
        assert q.expected_answer_points == []
        assert q.skill_tags == []
        assert q.follow_up_hints == []

    def test_evaluation_response_disclaimer_required(self):
        resp = InterviewEvaluationResponse(
            score=80.0,
            feedback="Good",
            strengths=["A"],
            missing_concepts=["B"],
            improvement_suggestions=["C"],
        )
        assert "AI estimate" in resp.disclaimer
        assert "objective measure" in resp.disclaimer

    def test_questions_request_defaults(self):
        req = InterviewQuestionsRequest(
            job_title="Test",
            job_description="Desc",
        )
        assert req.num_questions == 5
        assert req.categories == ["Technical", "Behavioral", "Situational"]
        assert req.candidate_skills == []
        assert req.missing_skills == []


class TestInterviewScoringConsistency:
    """Automated tests verifying rubric determinism, zero temperature, and semantic equivalence rules."""

    @pytest.fixture
    def pg_question_request(self):
        return InterviewEvaluationRequest(
            question=(
                "How would you design row-level multi-tenancy in PostgreSQL "
                "to strictly isolate tenant data at scale?"
            ),
            candidate_answer=(
                "Include tenant_id on shared tables, enforce PostgreSQL Row Level Security (RLS) "
                "using session settings set per transaction, and index tenant_id as the leading key."
            ),
            job_title="Senior Backend Engineer",
            expected_answer_points=[
                "Tenant discriminator column (tenant_id) with composite indexing",
                "PostgreSQL Row Level Security (RLS) policies",
                "Session/transaction context setting (SET LOCAL / current_setting)",
                "Defense against missing/bypassed context and connection pooling leaks",
            ],
            category="Technical",
        )

    def test_rubric_weights_sum_to_one(self):
        assert pytest.approx(sum(RUBRIC_WEIGHTS.values()), abs=1e-9) == 1.0

    def test_evaluation_uses_zero_temperature(self, pg_question_request):
        payload = {
            "rubric": {
                "technical_accuracy": 90.0,
                "concept_coverage": 75.0,
                "depth_and_tradeoffs": 80.0,
                "clarity_and_structure": 85.0,
            },
            "concept_assessments": [
                {"concept": "Tenant discriminator column (tenant_id) with composite indexing", "status": "covered"},
                {"concept": "PostgreSQL Row Level Security (RLS) policies", "status": "covered"},
                {"concept": "Session/transaction context setting (SET LOCAL / current_setting)", "status": "covered"},
                {"concept": "Defense against missing/bypassed context and connection pooling leaks", "status": "missing"},
            ],
            "score": 82.0,
            "feedback": "Strong technical foundation.",
            "strengths": ["RLS + tenant_id indexing"],
            "missing_concepts": ["Connection pooling context leakage"],
            "improvement_suggestions": ["Mention SET LOCAL with PgBouncer transaction pooling"],
        }

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, "generate_text", return_value=json.dumps(payload)) as mock_gen:
                evaluate_interview_answer(pg_question_request)

        mock_gen.assert_called_once()
        assert mock_gen.call_args.kwargs["temperature"] == 0.0

    def test_deterministic_weighted_score_overrides_inconsistent_llm_raw_score(self, pg_question_request):
        """Even if an LLM emits an arbitrary raw 'score', Python computes the exact rubric weight total."""
        payload = {
            "rubric": {
                "technical_accuracy": 90.0,   # 0.40 * 90 = 36.0
                "concept_coverage": 10.0,     # Overridden by concept_assessments: 3 covered + 1 partial = 3.5/4 = 87.5 -> 0.35 * 87.5 = 30.625
                "depth_and_tradeoffs": 80.0,  # 0.15 * 80 = 12.0
                "clarity_and_structure": 90.0 # 0.10 * 90 = 9.0
            },
            "concept_assessments": [
                {"concept": "Tenant discriminator column (tenant_id) with composite indexing", "status": "covered"},
                {"concept": "PostgreSQL Row Level Security (RLS) policies", "status": "covered"},
                {"concept": "Session/transaction context setting (SET LOCAL / current_setting)", "status": "covered"},
                {"concept": "Defense against missing/bypassed context and connection pooling leaks", "status": "partial"},
            ],
            "score": 61.0,  # Intentionally mismatched raw LLM guess
            "feedback": "Accurate and thorough.",
            "strengths": ["RLS and indexing"],
            "missing_concepts": [],
            "improvement_suggestions": ["Discuss FORCE ROW LEVEL SECURITY"],
        }

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, "generate_text", return_value=json.dumps(payload)):
                result = evaluate_interview_answer(pg_question_request)

        # 36.0 + 30.625 + 12.0 + 9.0 = 87.625 -> 87.6
        assert result.score == 87.6
        assert result.rubric_breakdown is not None
        assert result.rubric_breakdown.concept_coverage == 87.5
        assert len(result.concept_assessments) == 4

    def test_paraphrased_equivalent_assessments_produce_identical_scores(self, pg_question_request):
        """Semantically equivalent assessments with identical concept coverage yield identical scores."""
        base_payload = {
            "rubric": {
                "technical_accuracy": 90.0,
                "concept_coverage": 70.0,  # different noisy raw value
                "depth_and_tradeoffs": 80.0,
                "clarity_and_structure": 85.0,
            },
            "concept_assessments": [
                {"concept": "Tenant discriminator column (tenant_id) with composite indexing", "status": "covered"},
                {"concept": "PostgreSQL Row Level Security (RLS) policies", "status": "covered"},
                {"concept": "Session/transaction context setting (SET LOCAL / current_setting)", "status": "covered"},
                {"concept": "Defense against missing/bypassed context and connection pooling leaks", "status": "partial"},
            ],
            "score": 85.0,
            "feedback": "Textbook explanation.",
            "strengths": ["Clear RLS design"],
            "missing_concepts": [],
            "improvement_suggestions": ["Cover SUPERUSER bypass"],
        }
        paraphrased_payload = {
            **base_payload,
            "rubric": {
                **base_payload["rubric"],
                "concept_coverage": 95.0,  # another noisy raw value
            },
            "score": 70.0,  # simulated LLM score drift on paraphrased phrasing
            "feedback": "Plain-English paraphrased explanation covering identical concepts.",
        }

        req_paraphrased = pg_question_request.model_copy(
            update={
                "candidate_answer": (
                    "Attach an organization key to every table, put composite indexes on that key first, "
                    "let Postgres row policies filter queries from a transaction-scoped session setting, "
                    "and prevent pooler leakage."
                )
            }
        )

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, "generate_text", side_effect=[
                json.dumps(base_payload),
                json.dumps(paraphrased_payload),
            ]):
                res1 = evaluate_interview_answer(pg_question_request)
                res2 = evaluate_interview_answer(req_paraphrased)

        assert res1.score == res2.score

    def test_factual_inaccuracy_cap_prevents_inflated_score(self, pg_question_request):
        """A fluent but factually wrong answer cannot receive a high score."""
        payload = {
            "rubric": {
                "technical_accuracy": 5.0,
                "concept_coverage": 80.0,
                "depth_and_tradeoffs": 60.0,
                "clarity_and_structure": 90.0,
            },
            "concept_assessments": [
                {"concept": "Tenant discriminator column (tenant_id) with composite indexing", "status": "missing"},
                {"concept": "PostgreSQL Row Level Security (RLS) policies", "status": "missing"},
                {"concept": "Session/transaction context setting (SET LOCAL / current_setting)", "status": "missing"},
                {"concept": "Defense against missing/bypassed context and connection pooling leaks", "status": "missing"},
            ],
            "score": 55.0,
            "feedback": "Factually incorrect claims about PostgreSQL isolation.",
            "strengths": [],
            "missing_concepts": pg_question_request.expected_answer_points,
            "improvement_suggestions": ["Study PostgreSQL RLS and tenant isolation patterns"],
        }

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, "generate_text", return_value=json.dumps(payload)):
                result = evaluate_interview_answer(pg_question_request)

        assert result.score <= 15.0

    def test_empty_candidate_answer_returns_zero_without_provider_call(self, pg_question_request):
        empty_req = pg_question_request.model_copy(update={"candidate_answer": "   "})
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            result = evaluate_interview_answer(empty_req)
        mock_factory.assert_not_called()
        assert result.score == 0.0
        assert result.missing_concepts == pg_question_request.expected_answer_points

    def test_prompt_enforces_semantic_equivalence_and_rubric_weights(self, pg_question_request):
        prompt = _build_evaluation_prompt(pg_question_request)
        assert "technical_accuracy (weight 40%)" in prompt
        assert "concept_coverage (weight 35%)" in prompt
        assert "depth_and_tradeoffs (weight 15%)" in prompt
        assert "clarity_and_structure (weight 10%)" in prompt
        assert "SEMANTIC MEANING" in prompt
        assert "Keyword stuffing" in prompt


class TestInterviewGroqRoutingAndErrors:
    """Tests proving Interview Practice uses Groq openai/gpt-oss-120b (never Gemini) and handles errors."""

    def test_generate_questions_uses_groq_120b_without_gemini(self):
        from ..config import ai_settings

        payload = {
            "questions": [
                {
                    "question_id": 1,
                    "question": "How do you optimize PostgreSQL indexes?",
                    "category": "Technical",
                    "difficulty": "Medium",
                    "expected_answer_points": ["EXPLAIN ANALYZE", "Composite index"],
                    "skill_tags": ["PostgreSQL"],
                    "follow_up_hints": ["Index selectivity"],
                }
            ]
        }
        req = InterviewQuestionsRequest(
            job_title="Backend Engineer",
            job_description="Build Python and PostgreSQL APIs.",
            candidate_skills=["Python"],
            missing_skills=["PostgreSQL"],
            num_questions=1,
        )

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

            res = generate_interview_questions(req)

        mock_gemini_cls.assert_not_called()
        create_kwargs = mock_client.chat.completions.create.call_args.kwargs
        assert create_kwargs["model"] == "openai/gpt-oss-120b"
        assert create_kwargs["max_completion_tokens"] >= 6144
        assert res.total_questions == 1
        assert res.questions[0].question_id == 1

    def test_evaluate_answer_uses_groq_120b_without_gemini(self):
        from ..config import ai_settings

        payload = {
            "rubric": {
                "technical_accuracy": 90.0,
                "concept_coverage": 100.0,
                "depth_and_tradeoffs": 80.0,
                "clarity_and_structure": 90.0,
            },
            "concept_assessments": [
                {"concept": "EXPLAIN ANALYZE", "status": "covered", "evidence": "Used EXPLAIN ANALYZE"},
            ],
            "score": 92.0,
            "feedback": "Solid explanation.",
            "strengths": ["Clear indexing approach"],
            "missing_concepts": [],
            "improvement_suggestions": ["Mention partial indexes"],
        }
        req = InterviewEvaluationRequest(
            question="How do you optimize slow SQL queries?",
            candidate_answer="I run EXPLAIN ANALYZE and create appropriate composite indexes.",
            job_title="Backend Engineer",
            expected_answer_points=["EXPLAIN ANALYZE"],
            category="Technical",
        )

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

            res = evaluate_interview_answer(req)

        mock_gemini_cls.assert_not_called()
        create_kwargs = mock_client.chat.completions.create.call_args.kwargs
        assert create_kwargs["model"] == "openai/gpt-oss-120b"
        assert create_kwargs["temperature"] == 0.0
        assert create_kwargs["max_completion_tokens"] >= 6144
        assert res.score == 92.0
        assert res.rubric_breakdown is not None

    @pytest.mark.parametrize(
        "bad_payload",
        [
            '{"questions": [{"question_id": 1, "question": "Truncated',
            "not json",
            "",
            "[]",
            "{}",
            '{"questions": "not-a-list"}',
            '{"questions": ["not-a-dict"]}',
            json.dumps({"questions": [{"question_id": 1, "question": "Q", "category": "InvalidCat"}]}),
        ],
    )
    def test_generate_questions_malformed_and_truncated_raise(self, bad_payload):
        from ..exceptions import MalformedResponseError

        req = InterviewQuestionsRequest(
            job_title="Backend Engineer",
            job_description="Build APIs.",
            num_questions=1,
        )
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.return_value = bad_payload
            mock_factory.return_value = mock_provider

            with pytest.raises(MalformedResponseError):
                generate_interview_questions(req)

    @pytest.mark.parametrize(
        "bad_payload",
        [
            '{"score": 80, "feedback": "Trunc',
            "not json",
            "",
            "[]",
            "{}",
            json.dumps({"score": 80, "feedback": "ok", "strengths": "not-a-list"}),
        ],
    )
    def test_evaluate_answer_malformed_and_truncated_raise(self, bad_payload):
        from ..exceptions import MalformedResponseError

        req = InterviewEvaluationRequest(
            question="Explain indexes",
            candidate_answer="B-tree indexes speed up lookups.",
            job_title="Backend Engineer",
        )
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.return_value = bad_payload
            mock_factory.return_value = mock_provider

            with pytest.raises(MalformedResponseError):
                evaluate_interview_answer(req)

    def test_groq_truncated_rate_limit_and_timeout_errors_propagate(self):
        import httpx
        from groq import APITimeoutError, RateLimitError as GroqRateLimitError
        from ..config import ai_settings
        from ..exceptions import MalformedResponseError, RateLimitError, TimeoutError as AITimeoutError

        q_req = InterviewQuestionsRequest(
            job_title="Backend Engineer",
            job_description="Build APIs.",
            num_questions=1,
        )
        e_req = InterviewEvaluationRequest(
            question="Explain indexes",
            candidate_answer="B-tree indexes speed up lookups.",
            job_title="Backend Engineer",
        )
        http_req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")

        with patch("backend.app.ai.providers.groq_provider.Groq") as mock_groq_cls, \
             patch.object(ai_settings, "groq_api_key", "test-groq-key"):
            mock_client = MagicMock()
            mock_groq_cls.return_value = mock_client

            # finish_reason="length" with truncated JSON -> MalformedResponseError
            trunc_choice = MagicMock()
            trunc_choice.finish_reason = "length"
            trunc_choice.message.content = '{"questions": [{"question_id": 1'
            mock_client.chat.completions.create.return_value = MagicMock(choices=[trunc_choice])
            with pytest.raises(MalformedResponseError, match="finish_reason=length"):
                generate_interview_questions(q_req)

            trunc_eval = MagicMock()
            trunc_eval.finish_reason = "length"
            trunc_eval.message.content = '{"score": 8'
            mock_client.chat.completions.create.return_value = MagicMock(choices=[trunc_eval])
            with pytest.raises(MalformedResponseError, match="finish_reason=length"):
                evaluate_interview_answer(e_req)

            # RateLimitError from Groq -> RateLimitError
            rate_resp = httpx.Response(429, request=http_req)
            mock_client.chat.completions.create.side_effect = GroqRateLimitError(
                "rate limit", response=rate_resp, body=None
            )
            with pytest.raises(RateLimitError):
                generate_interview_questions(q_req)
            with pytest.raises(RateLimitError):
                evaluate_interview_answer(e_req)

            # APITimeoutError from Groq -> TimeoutError
            mock_client.chat.completions.create.side_effect = APITimeoutError(request=http_req)
            with pytest.raises(AITimeoutError):
                generate_interview_questions(q_req)
            with pytest.raises(AITimeoutError):
                evaluate_interview_answer(e_req)


@pytest.mark.skipif(
    os.getenv("RUN_REAL_AI_TESTS") != "1",
    reason="Live AI API consistency test; set RUN_REAL_AI_TESTS=1 to execute against configured provider.",
)
class TestInterviewLiveConsistency:
    """Live provider consistency test across 6 canonical answer profiles."""

    def test_postgresql_multitenancy_consistency_profiles(self):
        question = (
            "How would you design row-level multi-tenancy in PostgreSQL "
            "to strictly isolate tenant data at scale?"
        )
        expected = [
            "Tenant discriminator column (tenant_id) with composite indexing",
            "PostgreSQL Row Level Security (RLS) policies",
            "Session/transaction context setting (SET LOCAL / current_setting)",
            "Defense against missing/bypassed context and connection pooling leaks",
        ]
        strong_answer = (
            "Add a NOT NULL tenant_id column to shared tables with composite B-tree indexes "
            "(tenant_id, id) so tenant queries stay fast. Enable Row Level Security (FORCE ROW LEVEL SECURITY "
            "for non-superusers) with USING and WITH CHECK policies tied to current_setting('app.tenant_id', true). "
            "Set the tenant via SET LOCAL inside each transaction so PgBouncer transaction pooling cannot leak tenant state, "
            "and fail closed when the setting is unset."
        )
        paraphrased_strong = (
            "Every shared table gets a required organization identifier column indexed first in composite keys "
            "for efficient per-customer lookups. Enforce isolation inside PostgreSQL itself using row-level access policies "
            "checking a per-transaction session variable for both reads and writes, forcing policies even on table owners. "
            "Inject that context only for the current transaction via transaction-scoped SET so pooled connections never bleed across customers, "
            "and ensure empty settings reject rows safely."
        )

        answers = {
            "completely_incorrect": (
                "Store every user's password in plain text inside localStorage and let the React frontend filter JSON rows after SELECT *."
            ),
            "partially_correct": (
                "Add a tenant_id column to every table and remember to include WHERE tenant_id = ? in all SQL queries."
            ),
            "short_relevant": (
                "Use a tenant_id column with PostgreSQL Row Level Security policies."
            ),
            "strong": strong_answer,
            "paraphrased_strong": paraphrased_strong,
            "strong_repeated": strong_answer,
        }

        scores = {}
        for label, ans in answers.items():
            res = evaluate_interview_answer(
                InterviewEvaluationRequest(
                    question=question,
                    candidate_answer=ans,
                    job_title="Backend Engineer",
                    expected_answer_points=expected,
                    category="Technical",
                )
            )
            scores[label] = res.score

        assert scores["completely_incorrect"] <= 20.0, f"Scores: {scores}"
        assert scores["completely_incorrect"] < scores["short_relevant"] < scores["strong"], f"Scores: {scores}"
        assert scores["completely_incorrect"] < scores["partially_correct"] < scores["strong"], f"Scores: {scores}"
        assert abs(scores["strong"] - scores["paraphrased_strong"]) <= 5.0, f"Semantic gap too large: {scores}"
        assert abs(scores["strong"] - scores["strong_repeated"]) <= 1.0, f"Repeat variance too large: {scores}"
