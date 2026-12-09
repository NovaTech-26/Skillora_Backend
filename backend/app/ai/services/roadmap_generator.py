"""Learning Roadmap Generator for Skillora Day 6.

Generates structured, step-by-step learning plans for missing or partially matched skills
using the cloud provider interface. No local LLM or Ollama.
"""

import json
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any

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


def _build_roadmap_prompt(request: LearningRoadmapRequest) -> str:
    """Build a focused prompt for learning roadmap generation."""
    prioritized_missing = list(dict.fromkeys(request.missing_skills))[:6]
    remaining_slots = max(0, 8 - len(prioritized_missing))
    prioritized_partial = list(dict.fromkeys(request.partially_matched_skills))[:remaining_slots]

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


def generate_learning_roadmap(request: LearningRoadmapRequest) -> LearningRoadmapResponse:
    """Generate a learning roadmap using the configured cloud AI provider.

    Args:
        request: LearningRoadmapRequest with missing skills, job title, and candidate level.

    Returns:
        LearningRoadmapResponse with ordered steps, resources, and metadata.
    """
    provider = ProviderFactory.get_provider(request.provider_override)

    system_prompt = (
        "You are Skillora Learning Roadmap Generator. "
        "Create structured, actionable learning plans with verified resources. "
        "Return only valid JSON matching the exact structure requested. No markdown."
    )

    prompt = _build_roadmap_prompt(request)

    data: Optional[Dict[str, Any]] = None
    last_error: Optional[Exception] = None
    for attempt in range(2):
        try:
            raw_response = provider.generate_text(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.2,
                response_format={"type": "json_object"}
            )
            cleaned = raw_response.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            elif cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            data = json.loads(cleaned.strip())
            break
        except (AuthenticationError, RateLimitError, ProviderError):
            raise
        except (AITimeoutError, NetworkError) as exc:
            last_error = exc
            if attempt == 0:
                continue
            raise
        except (json.JSONDecodeError, MalformedResponseError, TypeError, ValueError) as exc:
            last_error = exc
            if attempt == 0:
                continue
            raise MalformedResponseError(f"Failed to parse learning roadmap JSON: {exc}") from exc

    if data is None:
        raise MalformedResponseError(f"Failed to generate learning roadmap: {last_error}")

    # Parse and validate roadmap steps
    steps: List[RoadmapStep] = []
    for i, step_data in enumerate(data.get("roadmap_steps", [])):
        # Parse resources
        resources = []
        for r in step_data.get("resources", []):
            resources.append(RoadmapResource(
                title=r.get("title", "Untitled Resource"),
                url=r.get("url"),
                resource_type=r.get("resource_type", "documentation"),
                is_free=r.get("is_free", True),
            ))

        # If no resources provided by LLM, add curated fallbacks
        if not resources:
            skill_name = step_data.get("skill_name", "")
            step_order = step_data.get("step_order", 1)
            resources = _get_curated_resources(skill_name, step_order)

        step = RoadmapStep(
            skill_name=step_data.get("skill_name", f"Skill {i+1}"),
            step_order=int(step_data.get("step_order", 1)),
            learning_objective=step_data.get("learning_objective", "Learn this skill"),
            estimated_duration_hours=float(step_data.get("estimated_duration_hours", 4.0)),
            resources=resources,
            status=step_data.get("status", "pending"),
            prerequisites=step_data.get("prerequisites", []),
        )
        steps.append(step)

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