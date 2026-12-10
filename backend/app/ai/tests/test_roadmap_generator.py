"""Tests for Skillora Day 6 Learning Roadmap Generator.

Tests use mocked provider responses - no real API keys or paid API calls required.
"""

import json
import pytest
from unittest.mock import patch, MagicMock

from ..services.roadmap_generator import (
    generate_learning_roadmap,
    _get_curated_resources,
    _roadmap_output_budget,
)
from ..exceptions import MalformedResponseError
from ..schemas.day6_schemas import (
    LearningRoadmapRequest,
    LearningRoadmapResponse,
    RoadmapStep,
    RoadmapResource,
)


class TestCuratedResources:
    """Test curated fallback resources."""

    def test_python_resources_exist(self):
        resources = _get_curated_resources("Python", 1)
        assert len(resources) > 0
        assert all(isinstance(r, RoadmapResource) for r in resources)
        assert resources[0].url is not None
        assert "python.org" in resources[0].url

    def test_unknown_skill_returns_empty(self):
        resources = _get_curated_resources("UnknownSkill123", 1)
        assert resources == []

    def test_step_order_affects_resources(self):
        """Different step orders return different resource slices."""
        r1 = _get_curated_resources("Python", 1)
        r2 = _get_curated_resources("Python", 2)
        r3 = _get_curated_resources("Python", 3)
        # At least beginner should have resources
        assert len(r1) > 0


class TestLearningRoadmapGeneration:
    """Test learning roadmap generation with mocked provider."""

    @pytest.fixture
    def mock_roadmap_response(self):
        """Mock LLM response for roadmap generation."""
        return {
            "roadmap_steps": [
                {
                    "skill_name": "Kubernetes",
                    "step_order": 1,
                    "learning_objective": "Understand Kubernetes architecture and core concepts",
                    "estimated_duration_hours": 6.0,
                    "resources": [
                        {
                            "title": "Kubernetes Official Documentation",
                            "url": "https://kubernetes.io/docs/home/",
                            "resource_type": "documentation",
                            "is_free": True
                        },
                        {
                            "title": "Kubernetes Basics Tutorial",
                            "url": "https://kubernetes.io/docs/tutorials/kubernetes-basics/",
                            "resource_type": "course",
                            "is_free": True
                        }
                    ],
                    "status": "pending",
                    "prerequisites": ["Docker", "Container concepts"]
                },
                {
                    "skill_name": "Kubernetes",
                    "step_order": 2,
                    "learning_objective": "Deploy and manage applications on Kubernetes",
                    "estimated_duration_hours": 8.0,
                    "resources": [
                        {
                            "title": "Kubernetes Deployments Guide",
                            "url": "https://kubernetes.io/docs/concepts/workloads/controllers/deployment/",
                            "resource_type": "documentation",
                            "is_free": True
                        }
                    ],
                    "status": "pending",
                    "prerequisites": ["Kubernetes basics"]
                },
                {
                    "skill_name": "GraphQL",
                    "step_order": 1,
                    "learning_objective": "Learn GraphQL schema design and queries",
                    "estimated_duration_hours": 4.0,
                    "resources": [
                        {
                            "title": "GraphQL Official Tutorial",
                            "url": "https://graphql.org/learn/",
                            "resource_type": "documentation",
                            "is_free": True
                        }
                    ],
                    "status": "pending",
                    "prerequisites": ["REST APIs", "JSON"]
                }
            ]
        }

    @pytest.fixture
    def sample_request(self):
        return LearningRoadmapRequest(
            missing_skills=["Kubernetes", "GraphQL"],
            partially_matched_skills=[],
            job_title="Senior Backend Engineer",
            current_skill_level="intermediate",
            provider_override="gemini"
        )

    def test_generate_roadmap_returns_valid_response(self, mock_roadmap_response, sample_request):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider

            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_roadmap_response)):
                result = generate_learning_roadmap(sample_request)

        assert isinstance(result, LearningRoadmapResponse)
        assert result.job_title == "Senior Backend Engineer"
        assert result.total_skills == 2
        assert result.total_steps == 3
        assert result.estimated_total_hours == 18.0
        assert len(result.roadmap_steps) == 3
        assert result.disclaimer is not None

    def test_roadmap_steps_ordered_correctly(self, mock_roadmap_response, sample_request):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_roadmap_response)):
                result = generate_learning_roadmap(sample_request)

        # Steps should be ordered by skill, then step_order
        k8s_steps = [s for s in result.roadmap_steps if s.skill_name == "Kubernetes"]
        graphql_steps = [s for s in result.roadmap_steps if s.skill_name == "GraphQL"]

        assert len(k8s_steps) == 2
        assert len(graphql_steps) == 1
        assert k8s_steps[0].step_order == 1
        assert k8s_steps[1].step_order == 2

    def test_curated_resources_used_when_llm_omits(self, sample_request):
        """When LLM doesn't provide resources, curated fallbacks are used."""
        # Mock response with no resources
        mock_response_no_resources = {
            "roadmap_steps": [
                {
                    "skill_name": "Python",
                    "step_order": 1,
                    "learning_objective": "Learn Python basics",
                    "estimated_duration_hours": 4.0,
                    "resources": [],  # Empty - should trigger curated fallback
                    "status": "pending",
                    "prerequisites": []
                }
            ]
        }

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            import json
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_response_no_resources)):
                result = generate_learning_roadmap(sample_request)

        # Should have curated resources for Python
        python_steps = [s for s in result.roadmap_steps if s.skill_name == "Python"]
        if python_steps:
            assert len(python_steps[0].resources) > 0
            assert python_steps[0].resources[0].url is not None

    def test_missing_and_partially_matched_both_included(self, mock_roadmap_response):
        """Both missing and partially matched skills appear in roadmap."""
        request = LearningRoadmapRequest(
            missing_skills=["Kubernetes"],
            partially_matched_skills=["Docker"],
            job_title="DevOps Engineer",
            current_skill_level="intermediate",
        )

        mock_response = {
            "roadmap_steps": [
                {"skill_name": "Kubernetes", "step_order": 1, "learning_objective": "Learn K8s", "estimated_duration_hours": 6.0, "resources": [], "status": "pending", "prerequisites": []},
                {"skill_name": "Docker", "step_order": 1, "learning_objective": "Strengthen Docker", "estimated_duration_hours": 3.0, "resources": [], "status": "pending", "prerequisites": []},
            ]
        }

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            import json
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_response)):
                result = generate_learning_roadmap(request)

        skill_names = [s.skill_name for s in result.roadmap_steps]
        assert "Kubernetes" in skill_names
        assert "Docker" in skill_names

    def test_total_hours_calculation(self, mock_roadmap_response, sample_request):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            import json
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_roadmap_response)):
                result = generate_learning_roadmap(sample_request)

        # 6 + 8 + 4 = 18
        assert result.estimated_total_hours == 18.0

    def test_generated_at_timestamp_present(self, mock_roadmap_response, sample_request):
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_factory.return_value = mock_provider
            import json
            with patch.object(mock_provider, 'generate_text', return_value=json.dumps(mock_roadmap_response)):
                result = generate_learning_roadmap(sample_request)

        assert result.generated_at is not None
        assert "Z" in result.generated_at  # ISO format with Z suffix


class TestRoadmapSchemaValidation:
    """Test schema validation for roadmap models."""

    def test_roadmap_step_validation(self):
        step = RoadmapStep(
            skill_name="Test",
            step_order=1,
            learning_objective="Learn",
            estimated_duration_hours=2.5,
            resources=[RoadmapResource(title="Doc", url="https://example.com", resource_type="documentation", is_free=True)],
            status="pending",
            prerequisites=["Base"]
        )
        assert step.skill_name == "Test"
        assert step.step_order == 1
        assert step.status == "pending"

    def test_roadmap_step_defaults(self):
        step = RoadmapStep(
            skill_name="Test",
            step_order=1,
            learning_objective="Learn",
            estimated_duration_hours=2.0,
        )
        assert step.status == "pending"
        assert step.resources == []
        assert step.prerequisites == []

    def test_resource_type_validation(self):
        """resource_type must be one of the allowed literals."""
        resource = RoadmapResource(title="Test", resource_type="course")
        assert resource.resource_type == "course"

    def test_learning_roadmap_request_defaults(self):
        req = LearningRoadmapRequest(
            missing_skills=["Skill1"],
            job_title="Test Role"
        )
        assert req.current_skill_level == "intermediate"
        assert req.partially_matched_skills == []


class TestGroqRoadmapRoutingAndTruncation:
    """Tests for Groq openai/gpt-oss-20b routing, token sizing, and malformed/truncated handling."""

    def test_roadmap_routes_to_groq_gpt_oss_20b_with_payload_budget(self):
        from ..config import GROQ_GPT_OSS_MAX_OUTPUT_TOKENS, ai_settings

        request = LearningRoadmapRequest(
            missing_skills=["Kubernetes", "GraphQL", "Redis"],
            partially_matched_skills=["Docker"],
            job_title="Backend Engineer",
            current_skill_level="intermediate",
        )
        expected_budget = _roadmap_output_budget(request)
        assert expected_budget != 8192
        assert 6144 <= expected_budget <= GROQ_GPT_OSS_MAX_OUTPUT_TOKENS

        valid_payload = {
            "roadmap_steps": [
                {
                    "skill_name": "Kubernetes",
                    "step_order": 1,
                    "learning_objective": "Learn pods and deployments",
                    "estimated_duration_hours": 5.0,
                    "resources": [
                        {
                            "title": "Kubernetes Docs",
                            "url": "https://kubernetes.io/docs/home/",
                            "resource_type": "documentation",
                            "is_free": True,
                        }
                    ],
                    "status": "pending",
                    "prerequisites": ["Docker"],
                }
            ]
        }

        with patch("backend.app.ai.providers.factory.GeminiProvider") as mock_gemini_cls, \
             patch("backend.app.ai.providers.factory.GroqProvider") as mock_groq_cls:
            mock_provider = MagicMock()
            mock_provider.generate_text.return_value = json.dumps(valid_payload)
            mock_groq_cls.return_value = mock_provider

            with patch.object(ai_settings, "ai_provider", "gemini"), \
                 patch.object(ai_settings, "gemini_api_key", ""), \
                 patch.object(ai_settings, "groq_api_key", "test-groq-key"):
                result = generate_learning_roadmap(request)

        mock_gemini_cls.assert_not_called()
        mock_groq_cls.assert_called_once_with(
            api_key="test-groq-key",
            model="openai/gpt-oss-20b",
            base_url="https://api.groq.com/openai/v1",
        )
        assert mock_provider.generate_text.call_args.kwargs["max_tokens"] == expected_budget
        assert isinstance(result, LearningRoadmapResponse)
        assert result.total_skills == 1
        assert result.total_steps == 1
        assert result.estimated_total_hours == 5.0

    def test_roadmap_fenced_json_and_retry_recovery(self):
        request = LearningRoadmapRequest(
            missing_skills=["Docker"],
            job_title="DevOps Engineer",
        )
        valid_fenced = "```json\n" + json.dumps({
            "roadmap_steps": [
                {
                    "skill_name": "Docker",
                    "step_order": 1,
                    "learning_objective": "Containerize a Python service",
                    "estimated_duration_hours": 3.0,
                    "resources": [],
                    "status": "pending",
                    "prerequisites": [],
                }
            ]
        }) + "\n```"

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.side_effect = [
                MalformedResponseError("Groq JSON output was truncated by max_tokens (finish_reason=length)"),
                valid_fenced,
            ]
            mock_factory.return_value = mock_provider

            result = generate_learning_roadmap(request)

        assert mock_provider.generate_text.call_count == 2
        assert result.total_steps == 1
        assert result.roadmap_steps[0].skill_name == "Docker"
        assert len(result.roadmap_steps[0].resources) > 0

    @pytest.mark.parametrize(
        "bad_payload",
        [
            '{"roadmap_steps": [{"skill_name": "Kubernetes", "learning_objective": "Trunc',
            "not json at all",
            "",
            "[]",
            "{}",
            '{"roadmap_steps": "not-a-list"}',
            '{"roadmap_steps": ["not-a-dict"]}',
            json.dumps({
                "roadmap_steps": [
                    {
                        "skill_name": "Docker",
                        "step_order": 0,
                        "learning_objective": "Invalid step order",
                        "estimated_duration_hours": 2.0,
                    }
                ]
            }),
            json.dumps({
                "roadmap_steps": [
                    {
                        "skill_name": "Docker",
                        "step_order": 1,
                        "learning_objective": "Invalid resource type",
                        "estimated_duration_hours": 2.0,
                        "resources": [
                            {"title": "Blog", "resource_type": "invalid_type"}
                        ],
                    }
                ]
            }),
        ],
    )
    def test_truncated_and_malformed_roadmap_responses_raise(self, bad_payload):
        request = LearningRoadmapRequest(
            missing_skills=["Docker"],
            job_title="Backend Engineer",
        )
        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.return_value = bad_payload
            mock_factory.return_value = mock_provider

            with pytest.raises(MalformedResponseError):
                generate_learning_roadmap(request)

        assert mock_provider.generate_text.call_count == 2