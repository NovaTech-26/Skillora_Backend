"""Interview Practice Service for Skillora Day 6.

Generates job-specific interview questions and evaluates candidate answers
using the cloud provider interface. No local LLM or Ollama.
"""

from typing import List, Optional, Dict, Any, Tuple

from ..config import GROQ_GPT_OSS_MAX_OUTPUT_TOKENS
from ..providers.factory import ProviderFactory
from ..schemas.day6_schemas import (
    InterviewQuestionsRequest,
    InterviewQuestionsResponse,
    InterviewQuestion,
    InterviewEvaluationRequest,
    InterviewEvaluationResponse,
    ConceptAssessment,
    InterviewRubricBreakdown,
)
from ..exceptions import MalformedResponseError
from .json_utils import parse_json_object


INTERVIEW_EVALUATION_MAX_TOKENS = min(6144, GROQ_GPT_OSS_MAX_OUTPUT_TOKENS)


def _interview_questions_output_budget(num_questions: int) -> int:
    """Size output budget for interview questions including reasoning tokens."""
    return min(max(6144, num_questions * 400 * 2), GROQ_GPT_OSS_MAX_OUTPUT_TOKENS)


# Consistent weighted rubric used for deterministic Python score computation
RUBRIC_WEIGHTS: Dict[str, float] = {
    "technical_accuracy": 0.40,
    "concept_coverage": 0.35,
    "depth_and_tradeoffs": 0.15,
    "clarity_and_structure": 0.10,
}

CONCEPT_STATUS_SCORES: Dict[str, float] = {
    "covered": 1.0,
    "partial": 0.5,
    "missing": 0.0,
}


def _build_interview_questions_prompt(request: InterviewQuestionsRequest) -> str:
    """Build the prompt for interview question generation."""
    categories_str = ", ".join(request.categories)
    difficulty_info = ""
    if request.difficulty_mix:
        diff_items = [f"{k}: {v}" for k, v in request.difficulty_mix.items()]
        difficulty_info = f"Difficulty distribution: {', '.join(diff_items)}. "

    candidate_skills_str = ", ".join(request.candidate_skills) if request.candidate_skills else "Not specified"
    missing_skills_str = ", ".join(request.missing_skills) if request.missing_skills else "Not specified"

    return f"""
Generate {request.num_questions} interview questions for the job role: '{request.job_title}'.

Job Description:
{request.job_description}

Candidate Profile:
- Known skills: {candidate_skills_str}
- Identified skill gaps: {missing_skills_str}

Requirements:
- Categories to cover: {categories_str}
- {difficulty_info}
- Questions should be specific to the job description and candidate's skill gaps
- Each question must include expected_answer_points (key concepts a strong answer should cover)
- Include skill_tags indicating which skills the question tests
- Include follow_up_hints for deeper exploration
- Mix of question types appropriate for the role

Return valid JSON with exactly this structure:
{{
  "questions": [
    {{
      "question_id": 1,
      "question": "Describe how you would design a scalable API rate limiter.",
      "category": "Technical",
      "difficulty": "Medium",
      "expected_answer_points": ["Token bucket algorithm", "Distributed systems considerations", "Redis implementation"],
      "skill_tags": ["System Design", "Redis", "APIs"],
      "follow_up_hints": ["How would you handle distributed rate limiting?", "What about fairness?"]
    }}
  ]
}}

Important:
- category must be one of: Technical, Behavioral, Situational
- difficulty must be one of: Easy, Medium, Hard
- question_id should be sequential starting from 1
- expected_answer_points should be specific and actionable
- If URL references needed, use generic references (e.g., "official documentation")
"""


def _build_evaluation_prompt(request: InterviewEvaluationRequest) -> str:
    """Build a structured, semantic-equivalence-aware rubric prompt for answer evaluation."""
    if request.expected_answer_points:
        points_lines = "\n".join(f"- {p}" for p in request.expected_answer_points)
        expected_points_str = (
            "\nExpected Key Concepts (evaluate each point by SEMANTIC meaning, not exact wording):\n"
            f"{points_lines}\n"
        )
        concept_assessment_instruction = (
            '- "concept_assessments": Return one object per expected key concept above in the same order, '
            'with "status" in {"covered", "partial", "missing"} based on whether the candidate '
            "demonstrated the underlying idea (even when paraphrased or phrased simply).\n"
        )
    else:
        expected_points_str = ""
        concept_assessment_instruction = (
            '- "concept_assessments": Return [] when no expected key concepts were provided.\n'
        )

    return f"""
Evaluate the candidate's answer for a {request.category} interview question for the role: '{request.job_title}'.

Question:
{request.question}

Candidate Answer:
{request.candidate_answer}
{expected_points_str}
Apply this FIXED weighted evaluation rubric (each dimension scored 0 to 100):
1. technical_accuracy (weight 40%): Factual & technical correctness. Penalize false claims, unsafe designs, or irrelevance heavily.
2. concept_coverage (weight 35%): Semantic coverage of the expected key concepts (or core principles if none listed).
3. depth_and_tradeoffs (weight 15%): Concrete mechanisms, edge cases, scaling/security trade-offs, and practical specificity.
4. clarity_and_structure (weight 10%): Logical coherence, directness, and clear explanation.

Scoring Calibration Bands (apply identically regardless of phrasing style):
- 90-100: Factually accurate, covers all/nearly all core concepts, explains mechanisms and trade-offs clearly.
- 70-89: Solid technical correctness covering most core concepts, with minor gaps in edge cases or trade-offs.
- 40-69: Partially correct or high-level; captures some valid ideas but omits key mechanisms or depth.
- 1-39: Minimal relevance or major technical gaps/misconceptions.
- 0: Completely incorrect, nonsensical, off-topic, or empty.

CRITICAL CONSISTENCY RULES:
- Judge SEMANTIC MEANING AND TECHNICAL CORRECTNESS, NEVER exact keyword matching.
- Paraphrased or plain-English answers that accurately explain the same concepts and mechanisms MUST receive the same rubric scores and concept statuses as textbook terminology.
- Keyword stuffing without coherent technical reasoning must NOT earn points.
- Concise strong answers must NOT be penalized for brevity on technical_accuracy or concept_coverage if all concepts are clearly explained; reflect missing examples/trade-offs only in depth_and_tradeoffs (15%).
- Confident-sounding but factually wrong or unrelated answers MUST score low on technical_accuracy (<= 20).

Return valid JSON with EXACTLY this structure:
{{
  "rubric": {{
    "technical_accuracy": 80.0,
    "concept_coverage": 75.0,
    "depth_and_tradeoffs": 70.0,
    "clarity_and_structure": 85.0
  }},
  "concept_assessments": [
    {{"concept": "Example expected point", "status": "covered", "evidence": "Candidate explained how ..."}}
  ],
  "score": 77.3,
  "feedback": "Clear summary of technical accuracy, concepts covered, and what to strengthen.",
  "strengths": ["Specific technical strength demonstrated"],
  "missing_concepts": ["Expected concept not adequately addressed"],
  "improvement_suggestions": [
    "Actionable next step tied directly to a missing concept or trade-off"
  ]
}}

Additional Requirements:
{concept_assessment_instruction}- All scores (rubric dimensions and score) must be between 0 and 100.
- Compute "score" consistently with the rubric weights (0.40*technical_accuracy + 0.35*concept_coverage + 0.15*depth_and_tradeoffs + 0.10*clarity_and_structure).
- missing_concepts should align with items marked "missing" or "partial" in concept_assessments.
- improvement_suggestions should be concrete, actionable technical next steps.
- Write feedback and improvement_suggestions in plain, natural English without referencing internal JSON key names (such as "depth_and_tradeoffs" or "technical_accuracy").
"""


def generate_interview_questions(request: InterviewQuestionsRequest) -> InterviewQuestionsResponse:
    """Generate job-specific interview questions using the configured cloud AI provider.

    Args:
        request: InterviewQuestionsRequest with job details, candidate profile, and preferences.

    Returns:
        InterviewQuestionsResponse with generated questions and metadata.
    """
    provider = ProviderFactory.get_interview_provider(request.provider_override)

    system_prompt = (
        "You are Skillora Interview Question Generator. "
        "Create targeted, realistic interview questions with clear evaluation criteria. "
        "Return only valid JSON matching the exact structure requested. No markdown."
    )

    prompt = _build_interview_questions_prompt(request)

    raw_response = provider.generate_text(
        prompt=prompt,
        system_prompt=system_prompt,
        temperature=0.3,
        max_tokens=_interview_questions_output_budget(request.num_questions),
        response_format={"type": "json_object"}
    )

    data = parse_json_object(raw_response, "interview questions")
    raw_questions = data.get("questions")
    if not isinstance(raw_questions, list):
        raise MalformedResponseError("Interview questions response must contain a 'questions' list.")

    questions: List[InterviewQuestion] = []
    for i, q_data in enumerate(raw_questions):
        if not isinstance(q_data, dict):
            raise MalformedResponseError(f"Interview question {i + 1} must be a JSON object.")
        try:
            question = InterviewQuestion(
                question_id=int(q_data.get("question_id", i + 1)),
                question=q_data.get("question", "Describe your experience with this topic."),
                category=q_data.get("category", "Technical"),
                difficulty=q_data.get("difficulty", "Medium"),
                expected_answer_points=q_data.get("expected_answer_points", []),
                skill_tags=q_data.get("skill_tags", []),
                follow_up_hints=q_data.get("follow_up_hints", []),
            )
        except (TypeError, ValueError) as exc:
            raise MalformedResponseError(
                f"Interview question {i + 1} failed schema validation: {exc}"
            ) from exc
        questions.append(question)

    categories_covered = list(set(q.category for q in questions))

    return InterviewQuestionsResponse(
        job_title=request.job_title,
        questions=questions,
        total_questions=len(questions),
        categories_covered=categories_covered,
    )


def _clamp_score(value: Any) -> float:
    """Safely convert a numeric value to a clamped 0.0-100.0 float."""
    try:
        num = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(100.0, num))


def _parse_concept_assessments(raw_assessments: Any) -> List[ConceptAssessment]:
    """Parse and validate concept_assessments from model JSON output."""
    if not isinstance(raw_assessments, list):
        return []

    parsed: List[ConceptAssessment] = []
    for item in raw_assessments:
        if not isinstance(item, dict):
            continue
        concept = str(item.get("concept", "")).strip()
        status_raw = str(item.get("status", "missing")).strip().lower()
        status = status_raw if status_raw in CONCEPT_STATUS_SCORES else "missing"
        evidence = str(item.get("evidence", "")).strip()
        if concept:
            parsed.append(ConceptAssessment(concept=concept, status=status, evidence=evidence))
    return parsed


def _compute_concept_coverage_from_assessments(
    assessments: List[ConceptAssessment],
    expected_answer_points: List[str],
) -> Optional[float]:
    """Deterministically map per-concept semantic assessments to a 0-100 score."""
    if not assessments:
        return None

    if not expected_answer_points:
        total = sum(CONCEPT_STATUS_SCORES[a.status] for a in assessments)
        return round((total / len(assessments)) * 100.0, 2)

    # Match assessments cleanly against expected_answer_points so omitted items count as missing (0.0)
    remaining = list(assessments)
    matched_scores: List[float] = []
    for idx, expected in enumerate(expected_answer_points):
        norm_exp = expected.strip().lower()
        match_idx = next(
            (i for i, a in enumerate(remaining)
             if a.concept.strip().lower() == norm_exp
             or norm_exp in a.concept.strip().lower()
             or a.concept.strip().lower() in norm_exp),
            None,
        )
        if match_idx is not None:
            matched_scores.append(CONCEPT_STATUS_SCORES[remaining.pop(match_idx).status])
        elif idx < len(assessments) and len(assessments) == len(expected_answer_points):
            matched_scores.append(CONCEPT_STATUS_SCORES[assessments[idx].status])
        else:
            matched_scores.append(0.0)

    return round((sum(matched_scores) / len(expected_answer_points)) * 100.0, 2)


def _compute_rubric_result(
    data: Dict[str, Any],
    expected_answer_points: List[str],
) -> Tuple[float, Optional[InterviewRubricBreakdown], List[ConceptAssessment]]:
    """Compute deterministic weighted score from rubric data when present, else clamp legacy score."""
    assessments = _parse_concept_assessments(data.get("concept_assessments"))
    raw_rubric = data.get("rubric")

    if not isinstance(raw_rubric, dict):
        # Backward compatibility for responses without structured rubric payload
        legacy_score = _clamp_score(data.get("score", 0.0))
        return legacy_score, None, assessments

    tech_acc = _clamp_score(raw_rubric.get("technical_accuracy", 0.0))
    depth = _clamp_score(raw_rubric.get("depth_and_tradeoffs", 0.0))
    clarity = _clamp_score(raw_rubric.get("clarity_and_structure", 0.0))

    assessed_coverage = _compute_concept_coverage_from_assessments(assessments, expected_answer_points)
    if assessed_coverage is not None and expected_answer_points:
        concept_cov = assessed_coverage
    else:
        concept_cov = _clamp_score(raw_rubric.get("concept_coverage", 0.0))

    weighted = (
        RUBRIC_WEIGHTS["technical_accuracy"] * tech_acc
        + RUBRIC_WEIGHTS["concept_coverage"] * concept_cov
        + RUBRIC_WEIGHTS["depth_and_tradeoffs"] * depth
        + RUBRIC_WEIGHTS["clarity_and_structure"] * clarity
    )

    # Factual accuracy safety cap: fluent nonsense or wrong core claims cannot score high
    if tech_acc <= 10.0:
        weighted = min(weighted, 15.0)
    elif tech_acc < 30.0:
        weighted = min(weighted, 35.0)

    breakdown = InterviewRubricBreakdown(
        technical_accuracy=round(tech_acc, 1),
        concept_coverage=round(concept_cov, 1),
        depth_and_tradeoffs=round(depth, 1),
        clarity_and_structure=round(clarity, 1),
    )
    return round(_clamp_score(weighted), 1), breakdown, assessments


def evaluate_interview_answer(request: InterviewEvaluationRequest) -> InterviewEvaluationResponse:
    """Evaluate a candidate's interview answer using a fixed rubric and deterministic scoring.

    Args:
        request: InterviewEvaluationRequest with question, answer, and expected points.

    Returns:
        InterviewEvaluationResponse with rubric-weighted score, breakdown, and actionable suggestions.
    """
    if not request.candidate_answer or not request.candidate_answer.strip():
        return InterviewEvaluationResponse(
            score=0.0,
            feedback="No candidate answer was provided.",
            strengths=[],
            missing_concepts=list(request.expected_answer_points),
            improvement_suggestions=[
                "Provide a structured answer addressing the core technical question and key concepts."
            ],
            rubric_breakdown=InterviewRubricBreakdown(
                technical_accuracy=0.0,
                concept_coverage=0.0,
                depth_and_tradeoffs=0.0,
                clarity_and_structure=0.0,
            ),
            concept_assessments=[
                ConceptAssessment(concept=p, status="missing", evidence="Answer was empty.")
                for p in request.expected_answer_points
            ],
        )

    provider = ProviderFactory.get_interview_provider(request.provider_override)

    system_prompt = (
        "You are Skillora Interview Evaluator. "
        "Evaluate candidate answers strictly using the fixed weighted rubric and semantic meaning, "
        "not keyword matching or phrasing style. "
        "Return only valid JSON matching the exact structure requested. No markdown."
    )

    prompt = _build_evaluation_prompt(request)

    raw_response = provider.generate_text(
        prompt=prompt,
        system_prompt=system_prompt,
        temperature=0.0,
        max_tokens=INTERVIEW_EVALUATION_MAX_TOKENS,
        response_format={"type": "json_object"}
    )

    data = parse_json_object(raw_response, "interview evaluation")
    if "score" not in data and "rubric" not in data:
        raise MalformedResponseError("Interview evaluation response must contain 'score' or 'rubric'.")

    try:
        score, breakdown, assessments = _compute_rubric_result(data, request.expected_answer_points)

        return InterviewEvaluationResponse(
            score=score,
            feedback=data.get("feedback", "No feedback provided."),
            strengths=data.get("strengths", []),
            missing_concepts=data.get("missing_concepts", []),
            improvement_suggestions=data.get("improvement_suggestions", []),
            rubric_breakdown=breakdown,
            concept_assessments=assessments,
        )
    except (TypeError, ValueError) as exc:
        raise MalformedResponseError(
            f"Interview evaluation response failed schema validation: {exc}"
        ) from exc