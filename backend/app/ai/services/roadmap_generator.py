"""Learning Roadmap Generator for Skillora Day 6.

Generates structured, step-by-step learning plans for missing or partially matched skills
using the cloud provider interface. No local LLM or Ollama.

Roadmap Generation is routed independently to Groq ``openai/gpt-oss-20b``
at ``https://api.groq.com/openai/v1`` (see
``ProviderFactory.get_roadmap_generation_provider``), while Resume Analysis
uses ``openai/gpt-oss-120b``. The two configurations are deliberately
independent so changing one model does not affect the other.
"""

from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Tuple

from ..config import GROQ_GPT_OSS_MAX_OUTPUT_TOKENS
from ..providers.factory import ProviderFactory
from ..schemas.day6_schemas import (
    LearningRoadmapRequest,
    LearningRoadmapResponse,
    RoadmapStep,
    RoadmapResource,
)
from ..exceptions import (
    AuthenticationError,
    MalformedResponseError,
    NetworkError,
    ProviderError,
    RateLimitError,
    TimeoutError as AITimeoutError,
)
from .json_utils import parse_json_object


# Curated fallback resources for common skills (used when LLM doesn't provide URLs)
CURATED_RESOURCES: Dict[str, List[RoadmapResource]] = {
    "python": [
        RoadmapResource(title="Python Official Tutorial", url="https://docs.python.org/3/tutorial/", resource_type="documentation", is_free=True),
        RoadmapResource(title="Real Python Articles", url="https://realpython.com/", resource_type="article", is_free=True),
        RoadmapResource(title="Automate the Boring Stuff with Python", url="https://automatetheboringstuff.com/", resource_type="book", is_free=True),
    ],
    "fastapi": [
        RoadmapResource(title="FastAPI Official Documentation", url="https://fastapi.tiangolo.com/", resource_type="documentation", is_free=True),
        RoadmapResource(title="FastAPI Tutorial - TestDriven.io", url="https://testdriven.io/blog/fastapi-crud/", resource_type="article", is_free=True),
    ],
    "docker": [
        RoadmapResource(title="Docker Official Documentation", url="https://docs.docker.com/", resource_type="documentation", is_free=True),
        RoadmapResource(title="Docker Curriculum", url="https://docker-curriculum.com/", resource_type="course", is_free=True),
    ],
    "kubernetes": [
        RoadmapResource(title="Kubernetes Official Documentation", url="https://kubernetes.io/docs/home/", resource_type="documentation", is_free=True),
        RoadmapResource(title="Kubernetes Basics Tutorial", url="https://kubernetes.io/docs/tutorials/kubernetes-basics/", resource_type="course", is_free=True),
    ],
    "postgresql": [
        RoadmapResource(title="PostgreSQL Official Documentation", url="https://www.postgresql.org/docs/", resource_type="documentation", is_free=True),
        RoadmapResource(title="PostgreSQL Tutorial", url="https://www.postgresqltutorial.com/", resource_type="article", is_free=True),
    ],
    "graphql": [
        RoadmapResource(title="GraphQL Official Documentation", url="https://graphql.org/learn/", resource_type="documentation", is_free=True),
        RoadmapResource(title="How to GraphQL", url="https://www.howtographql.com/", resource_type="course", is_free=True),
    ],
    "redis": [
        RoadmapResource(title="Redis Official Documentation", url="https://redis.io/documentation", resource_type="documentation", is_free=True),
        RoadmapResource(title="Redis University", url="https://university.redis.com/", resource_type="course", is_free=True),
    ],
    "aws": [
        RoadmapResource(title="AWS Documentation", url="https://docs.aws.amazon.com/", resource_type="documentation", is_free=True),
        RoadmapResource(title="AWS Skill Builder", url="https://skillbuilder.aws/", resource_type="course", is_free=True),
    ],
    "git": [
        RoadmapResource(title="Git Official Documentation", url="https://git-scm.com/doc", resource_type="documentation", is_free=True),
        RoadmapResource(title="Atlassian Git Tutorial", url="https://www.atlassian.com/git/tutorials", resource_type="article", is_free=True),
    ],
    "communication": [
        RoadmapResource(title="Effective Communication - Coursera", url="https://www.coursera.org/learn/effective-communication", resource_type="course", is_free=False),
        RoadmapResource(title="Harvard Business Review Communication Articles", url="https://hbr.org/topic/communication", resource_type="article", is_free=True),
    ],
    "problem solving": [
        RoadmapResource(title="Problem Solving Techniques - MindTools", url="https://www.mindtools.com/pages/main/newMN_TMC.htm", resource_type="article", is_free=True),
        RoadmapResource(title="LeetCode Practice", url="https://leetcode.com/", resource_type="practice", is_free=True),
    ],
}


def _get_curated_resources(skill_name: str, step_order: int) -> List[RoadmapResource]:
    """Get curated resources for a skill if available."""
    skill_lower = skill_name.lower()
    if skill_lower in CURATED_RESOURCES:
        resources = CURATED_RESOURCES[skill_lower]
        # Return appropriate resources based on step (beginner -> more advanced)
        if step_order == 1:
            return resources[:2]  # Beginner: docs + intro
        elif step_order == 2:
            return resources[1:3]  # Intermediate: tutorial + practice
        else:
            return resources[2:] if len(resources) > 2 else resources  # Advanced: deep dives
    return []


def _prioritized_skills(
    request: LearningRoadmapRequest,
) -> Tuple[List[str], List[str]]:
    """Return the capped (missing, partially_matched) skill lists used in the prompt.

    At most 6 missing skills first, then partially matched skills up to a
    total of 8 planned skills. This cap is also what the output-token
    budget below is sized from.
    """
    prioritized_missing = list(dict.fromkeys(request.missing_skills))[:6]
    remaining_slots = max(0, 8 - len(prioritized_missing))
    prioritized_partial = list(dict.fromkeys(request.partially_matched_skills))[:remaining_slots]
    return prioritized_missing, prioritized_partial


def _roadmap_output_budget(request: LearningRoadmapRequest) -> int:
    """Size the output-token budget from the expected roadmap payload.

    Groq ``openai/gpt-oss-20b`` supports up to 65,536 output tokens
    (131,072-token context window; see ``app/ai/config.py``), and its
    reasoning tokens count against the same budget. The previous code
    passed no ``max_tokens`` at all, inheriting the provider default of
    2,048 — easily exhausted by reasoning tokens alone, which truncated
    the JSON and made it unparseable.

    Instead of blindly copying a value such as 8192 from another
    provider/service, size from the payload this prompt can produce:
    at most 8 planned skills x 3 steps = 24 steps. A single step
    (keys, objective, 1-2 resources with URLs, prerequisites) is
    roughly 400 visible tokens; allow up to 2x that again for
    reasoning tokens on top of the visible JSON (3x visible total),
    with a 6,144 floor for small 1-2 skill roadmaps. The result is always
    clamped to Groq's documented 65,536 ceiling and the provider
    clamps again defensively.
    """
    prioritized_missing, prioritized_partial = _prioritized_skills(request)
    planned_skills = len(prioritized_missing) + len(prioritized_partial)
    visible_tokens = planned_skills * 3 * 400
    budget = max(6144, visible_tokens * 3)
    return min(budget, GROQ_GPT_OSS_MAX_OUTPUT_TOKENS)


# Backwards-compatible named constant for the common case, derived from
# the same payload sizing as _roadmap_output_budget().
ROADMAP_MAX_TOKENS = min(16_384, GROQ_GPT_OSS_MAX_OUTPUT_TOKENS)


def _build_roadmap_prompt(request: LearningRoadmapRequest) -> str:
    """Build a focused prompt for learning roadmap generation."""
    prioritized_missing, prioritized_partial = _prioritized_skills(request)

    return f"""
Generate a focused, step-by-step learning roadmap for a candidate targeting the job role: '{request.job_title}'.

Candidate Profile:
- Current skill level: {request.current_skill_level}
- Priority missing skills: {prioritized_missing}
- Partially matched skills (need strengthening): {prioritized_partial}

Requirements:
1. For EACH prioritized skill, create 1-3 concise learning steps ordered from beginner to advanced.
2. Each step must have: learning_objective, estimated_duration_hours, resources (title, URL if verified, type, free/paid), prerequisites.
3. Prioritize official documentation, reputable courses, and well-known practice platforms.
4. ONLY include URLs you are confident are correct and stable. If unsure, omit the URL (set to null).
5. Mark resources as free/paid accurately.
6. Keep descriptions crisp and realistic for a working student/developer.
7. Keep each learning_objective to one short sentence (at most 25 words) and at most 2 resources per step, so the JSON stays compact and complete.
8. Return ONLY the JSON object below — no prose, no markdown fences, no commentary before or after it.

Return valid JSON with exactly this structure:
{{
  "roadmap_steps": [
    {{
      "skill_name": "Skill Name",
      "step_order": 1,
      "learning_objective": "Understand basic syntax and concepts",
      "estimated_duration_hours": 4.0,
      "resources": [
        {{"title": "Resource Title", "url": "https://verified-url.com", "resource_type": "documentation", "is_free": true}}
      ],
      "status": "pending",
      "prerequisites": []
    }}
  ]
}}

Important:
- step_order resets to 1 for each new skill
- Order skills: missing skills first, then partially matched skills
- Within each skill, order steps from beginner (1) to advanced
- resource_type must be one of: documentation, course, article, video, practice, book, other
- If URL is not certain, use null
"""


def _parse_and_validate_roadmap_steps(data: Dict[str, Any]) -> List[RoadmapStep]:
    """Validate and convert raw roadmap JSON into RoadmapStep models."""
    if "roadmap_steps" not in data or not isinstance(data["roadmap_steps"], list):
        raise MalformedResponseError("Learning roadmap response must contain a 'roadmap_steps' list.")

    steps: List[RoadmapStep] = []
    for i, step_data in enumerate(data["roadmap_steps"]):
        if not isinstance(step_data, dict):
            raise MalformedResponseError(f"Learning roadmap step {i + 1} must be a JSON object.")

        raw_resources = step_data.get("resources")
        if raw_resources is not None and not isinstance(raw_resources, list):
            raise MalformedResponseError(f"Learning roadmap step {i + 1} 'resources' must be a list.")

        try:
            resources: List[RoadmapResource] = []
            for r in raw_resources or []:
                if not isinstance(r, dict):
                    continue
                is_free_val = r.get("is_free", True)
                resources.append(RoadmapResource(
                    title=r.get("title") or "Untitled Resource",
                    url=r.get("url"),
                    resource_type=r.get("resource_type") or "documentation",
                    is_free=True if is_free_val is None else is_free_val,
                ))

            raw_step_order = step_data.get("step_order", 1)
            step_order_val = 1 if raw_step_order is None else int(raw_step_order)
            skill_name_val = step_data.get("skill_name") or f"Skill {i+1}"

            # If no resources provided by LLM, add curated fallbacks
            if not resources:
                resources = _get_curated_resources(skill_name_val, step_order_val)

            raw_duration = step_data.get("estimated_duration_hours", 4.0)
            duration_val = 4.0 if raw_duration is None else float(raw_duration)
            raw_prereqs = step_data.get("prerequisites", [])
            prereqs_val = [] if raw_prereqs is None else raw_prereqs

            step = RoadmapStep(
                skill_name=skill_name_val,
                step_order=step_order_val,
                learning_objective=step_data.get("learning_objective") or "Learn this skill",
                estimated_duration_hours=duration_val,
                resources=resources,
                status=step_data.get("status") or "pending",
                prerequisites=prereqs_val,
            )
        except (TypeError, ValueError) as exc:
            raise MalformedResponseError(
                f"Learning roadmap step {i + 1} failed schema validation: {exc}"
            ) from exc

        steps.append(step)

    return steps


def generate_learning_roadmap(request: LearningRoadmapRequest) -> LearningRoadmapResponse:
    """Generate a learning roadmap using the configured cloud AI provider.

    Routes through ``ProviderFactory.get_roadmap_generation_provider``
    (Groq ``openai/gpt-oss-20b`` by default, independently of Resume
    Analysis) with an explicitly sized output budget so reasoning
    tokens cannot silently truncate the JSON.
    Truncated/malformed JSON from the provider — including the Groq
    ``finish_reason="length"`` case surfaced by the provider as
    ``MalformedResponseError`` — is retried once and then raised as a
    clear ``MalformedResponseError`` instead of a raw JSON error or a
    silently incomplete roadmap.

    Args:
        request: LearningRoadmapRequest with missing skills, job title, and candidate level.

    Returns:
        LearningRoadmapResponse with ordered steps, resources, and metadata.
    """
    provider = ProviderFactory.get_roadmap_generation_provider(request.provider_override)

    system_prompt = (
        "You are Skillora Learning Roadmap Generator. "
        "Create structured, actionable learning plans with verified resources. "
        "Return only valid JSON matching the exact structure requested. No markdown."
    )

    prompt = _build_roadmap_prompt(request)
    max_tokens = _roadmap_output_budget(request)

    steps: Optional[List[RoadmapStep]] = None
    last_error: Optional[Exception] = None
    for attempt in range(2):
        try:
            raw_response = provider.generate_text(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.2,
                max_tokens=max_tokens,
                response_format={"type": "json_object"}
            )
            # Handles fenced/prose-wrapped JSON and raises
            # MalformedResponseError on truncated/invalid payloads.
            data = parse_json_object(raw_response, "learning roadmap")
            steps = _parse_and_validate_roadmap_steps(data)
            break
        except (AuthenticationError, RateLimitError, ProviderError):
            raise
        except (AITimeoutError, NetworkError) as exc:
            last_error = exc
            if attempt == 0:
                continue
            raise
        except MalformedResponseError as exc:
            last_error = exc
            if attempt == 0:
                continue
            raise
        except (TypeError, ValueError) as exc:
            last_error = exc
            if attempt == 0:
                continue
            raise MalformedResponseError(f"Failed to parse learning roadmap JSON: {exc}") from exc

    if steps is None:
        raise MalformedResponseError(f"Failed to generate learning roadmap: {last_error}")

    # Calculate totals
    total_skills = len(set(s.skill_name for s in steps))
    total_steps = len(steps)
    estimated_total_hours = round(sum(s.estimated_duration_hours for s in steps), 1)

    return LearningRoadmapResponse(
        job_title=request.job_title,
        total_skills=total_skills,
        total_steps=total_steps,
        estimated_total_hours=estimated_total_hours,
        roadmap_steps=steps,
        generated_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    )
