"""Pydantic schemas for Day 5 Career Readiness Scoring."""

from typing import List, Optional
from pydantic import BaseModel, Field


class ScoreComponent(BaseModel):
    """Individual score component with explanation."""
    name: str = Field(..., description="Component name (e.g., 'Technical Skills', 'Experience')")
    score: float = Field(..., ge=0.0, le=100.0, description="Score from 0-100")
    weight: float = Field(..., ge=0.0, le=1.0, description="Weight in overall calculation")
    explanation: str = Field(..., description="Human-readable explanation of how score was derived")
    details: List[str] = Field(default_factory=list, description="Supporting details for the score")


class CareerScoreResponse(BaseModel):
    """Complete career readiness scoring response."""
    overall_score: float = Field(..., ge=0.0, le=100.0, description="Weighted overall score 0-100")
    technical_skill_score: float = Field(..., ge=0.0, le=100.0, description="Technical skill match score 0-100")
    qualification_score: float = Field(..., ge=0.0, le=100.0, description="Education/certification score 0-100")
    experience_score: float = Field(..., ge=0.0, le=100.0, description="Experience match score 0-100")

    # Component breakdown for explainability
    components: List[ScoreComponent] = Field(default_factory=list, description="Detailed score components")

    # Human-readable insights
    strengths: List[str] = Field(default_factory=list, description="Candidate strengths from analysis")
    weaknesses: List[str] = Field(default_factory=list, description="Critical gaps / weaknesses")
    improvement_suggestions: List[str] = Field(default_factory=list, description="Actionable improvement advice")

    # Metadata
    disclaimer: str = Field(
        default="This score is an automated assessment for informational purposes only and does not guarantee employment outcomes.",
        description="Required disclaimer"
    )
    evaluation_method: str = Field(
        default="Deterministic Python algorithm using evidence-based matching (Days 2-4 outputs). No LLM scoring.",
        description="How the score was computed"
    )