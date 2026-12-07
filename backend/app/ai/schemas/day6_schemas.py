"""Pydantic schemas for Day 6 Learning Roadmap + Interview Practice."""

from typing import List, Optional, Literal
from pydantic import BaseModel, Field


# =====================================================================
# Learning Roadmap Schemas
# =====================================================================

class RoadmapResource(BaseModel):
    """A single learning resource for a skill step."""
    title: str = Field(..., description="Resource title (e.g., 'Official Python Tutorial')")
    url: Optional[str] = Field(None, description="Verified resource URL. Never invented. Null if not available.")
    resource_type: Literal["documentation", "course", "article", "video", "practice", "book", "other"] = Field(
        default="documentation", description="Type of learning resource"
    )
    is_free: bool = Field(default=True, description="Whether the resource is free")


class RoadmapStep(BaseModel):
    """A single step in the learning roadmap for one skill."""
    skill_name: str = Field(..., description="Name of the skill this step belongs to")
    step_order: int = Field(..., ge=1, description="Order of this step within the skill (1 = beginner)")
    learning_objective: str = Field(..., description="What the learner should achieve in this step")
    estimated_duration_hours: float = Field(..., ge=0.5, description="Estimated hours to complete this step")
    resources: List[RoadmapResource] = Field(default_factory=list, description="Learning resources for this step")
    status: Literal["pending", "in_progress", "completed"] = Field(default="pending", description="Completion status")
    prerequisites: List[str] = Field(default_factory=list, description="Prerequisite skills or concepts")


class LearningRoadmapRequest(BaseModel):
    """Request to generate a learning roadmap."""
    missing_skills: List[str] = Field(..., description="Skills identified as missing or partially matched from skill matching")
    partially_matched_skills: List[str] = Field(default_factory=list, description="Skills that were partially matched (synonym match with evidence)")
    job_title: str = Field(..., description="Target job role title")
    current_skill_level: Literal["beginner", "intermediate", "advanced"] = Field(
        default="intermediate", description="Candidate's current overall skill level"
    )
    provider_override: Optional[str] = Field(None, description="Optional provider override (groq, gemini, openrouter)")


class LearningRoadmapResponse(BaseModel):
    """Complete learning roadmap response."""
    job_title: str = Field(..., description="Target job role")
    total_skills: int = Field(..., description="Total number of skills in roadmap")
    total_steps: int = Field(..., description="Total number of learning steps")
    estimated_total_hours: float = Field(..., description="Sum of estimated hours across all steps")
    roadmap_steps: List[RoadmapStep] = Field(default_factory=list, description="Ordered learning steps across all skills")
    generated_at: str = Field(..., description="ISO timestamp when roadmap was generated")
    disclaimer: str = Field(
        default="This roadmap is AI-generated guidance. Resource URLs should be verified. Adjust pacing to your learning style.",
        description="Required disclaimer"
    )


# =====================================================================
# Interview Practice Schemas
# =====================================================================

class InterviewQuestion(BaseModel):
    """A single interview question with metadata."""
    question_id: int = Field(..., ge=1, description="Unique question identifier")
    question: str = Field(..., description="The interview question text")
    category: Literal["Technical", "Behavioral", "Situational"] = Field(
        ..., description="Question category"
    )
    difficulty: Literal["Easy", "Medium", "Hard"] = Field(default="Medium", description="Difficulty level")
    expected_answer_points: List[str] = Field(
        default_factory=list, description="Key concepts/points a strong answer should cover"
    )
    skill_tags: List[str] = Field(default_factory=list, description="Skills this question tests")
    follow_up_hints: List[str] = Field(default_factory=list, description="Suggested follow-up directions")


class InterviewQuestionsRequest(BaseModel):
    """Request to generate interview questions."""
    job_title: str = Field(..., description="Target job role title")
    job_description: str = Field(..., description="Full job description text")
    candidate_skills: List[str] = Field(default_factory=list, description="Candidate's known skills")
    missing_skills: List[str] = Field(default_factory=list, description="Skills identified as gaps")
    num_questions: int = Field(default=5, ge=1, le=15, description="Number of questions to generate")
    categories: List[Literal["Technical", "Behavioral", "Situational"]] = Field(
        default_factory=lambda: ["Technical", "Behavioral", "Situational"],
        description="Question categories to include"
    )
    difficulty_mix: Optional[dict] = Field(
        default=None,
        description="Optional difficulty distribution, e.g., {'Easy': 2, 'Medium': 2, 'Hard': 1}"
    )
    provider_override: Optional[str] = Field(None, description="Optional provider override (groq, gemini, openrouter)")


class InterviewQuestionsResponse(BaseModel):
    """Response containing generated interview questions."""
    job_title: str = Field(..., description="Target job role")
    questions: List[InterviewQuestion] = Field(default_factory=list, description="Generated questions")
    total_questions: int = Field(..., description="Number of questions generated")
    categories_covered: List[str] = Field(default_factory=list, description="Categories represented")
    disclaimer: str = Field(
        default="Questions are AI-generated for practice. Actual interview questions may differ.",
        description="Required disclaimer"
    )


class InterviewEvaluationRequest(BaseModel):
    """Request to evaluate a candidate's interview answer."""
    question: str = Field(..., description="The interview question asked")
    candidate_answer: str = Field(..., description="Candidate's answer text")
    job_title: str = Field(..., description="Target job role")
    expected_answer_points: List[str] = Field(
        default_factory=list, description="Expected key points for a strong answer"
    )
    category: Literal["Technical", "Behavioral", "Situational"] = Field(
        default="Technical", description="Question category"
    )
    provider_override: Optional[str] = Field(None, description="Optional provider override (groq, gemini, openrouter)")


class ConceptAssessment(BaseModel):
    """Semantic coverage assessment for a single expected answer point."""
    concept: str = Field(..., description="Expected concept or point evaluated")
    status: Literal["covered", "partial", "missing"] = Field(..., description="Semantic coverage status")
    evidence: str = Field(default="", description="Brief evidence from candidate answer or why missing")


class InterviewRubricBreakdown(BaseModel):
    """Structured rubric dimension scores (0-100 each) used for deterministic weighting."""
    technical_accuracy: float = Field(..., ge=0.0, le=100.0, description="Factual & technical correctness (weight 0.40)")
    concept_coverage: float = Field(..., ge=0.0, le=100.0, description="Semantic coverage of expected concepts (weight 0.35)")
    depth_and_tradeoffs: float = Field(..., ge=0.0, le=100.0, description="Engineering depth, mechanisms, and trade-offs (weight 0.15)")
    clarity_and_structure: float = Field(..., ge=0.0, le=100.0, description="Clarity, coherence, and directness (weight 0.10)")


class InterviewEvaluationResponse(BaseModel):
    """Evaluation of a candidate's interview answer."""
    score: float = Field(..., ge=0.0, le=100.0, description="AI-estimated score 0-100")
    feedback: str = Field(..., description="Overall feedback summary")
    strengths: List[str] = Field(default_factory=list, description="Strengths demonstrated in the answer")
    missing_concepts: List[str] = Field(default_factory=list, description="Key concepts from expected points not addressed")
    improvement_suggestions: List[str] = Field(default_factory=list, description="Actionable suggestions for improvement")
    rubric_breakdown: Optional[InterviewRubricBreakdown] = Field(
        default=None,
        description="Structured rubric dimension scores used to compute the weighted score",
    )
    concept_assessments: List[ConceptAssessment] = Field(
        default_factory=list,
        description="Semantic coverage breakdown per expected answer concept",
    )
    disclaimer: str = Field(
        default="This score is an AI estimate for practice purposes only. It is not an objective measure of interview performance.",
        description="Required disclaimer about AI scoring limitations"
    )