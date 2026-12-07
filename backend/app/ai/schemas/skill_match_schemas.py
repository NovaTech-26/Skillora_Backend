from typing import List, Optional
from pydantic import BaseModel, Field


class SkillMatchItem(BaseModel):
    """Detailed skill match evaluation for a single job requirement."""
    skill_name: str = Field(..., description="Name of the skill from job description")
    status: str = Field(..., description="'matched', 'missing', or 'partial'")
    priority: str = Field(..., description="'high', 'medium', or 'low'")
    evidence: Optional[str] = Field(None, description="Supporting evidence from resume if matched/partial")
    explanation: str = Field(..., description="Explanation of match status")
    is_required: bool = Field(..., description="True if required, False if preferred")
    category: str = Field(default="technical", description="Skill category: 'technical', 'soft', 'tool', 'technology'")


class SkillMatchSummary(BaseModel):
    """Overall summary counts of skill matching results."""
    total_job_skills: int = Field(0, description="Total job skills evaluated")
    matched_skills: int = Field(0, description="Total matched skills")
    partially_matched_skills: int = Field(0, description="Total partially matched skills")
    missing_skills: int = Field(0, description="Total missing skills")
    required_skills_matched: int = Field(0, description="Required skills matched")
    required_skills_missing: int = Field(0, description="Required skills missing")
    preferred_skills_matched: int = Field(0, description="Preferred skills matched")
    preferred_skills_missing: int = Field(0, description="Preferred skills missing")


class SkillMatchResponse(BaseModel):
    """Comprehensive resume to job skill matching response."""
    match_score: float = Field(..., description="Match score percentage from 0 to 100")
    skill_evaluations: List[SkillMatchItem] = Field(default_factory=list, description="Evaluations for each job skill requirement")
    summary: SkillMatchSummary = Field(..., description="Overall gap and match summary counts")
    strengths: List[str] = Field(default_factory=list, description="Candidate strengths based on matched skills")
    weaknesses: List[str] = Field(default_factory=list, description="Candidate weaknesses / critical missing skills")
    recommendations: List[str] = Field(default_factory=list, description="Actionable recommendations to improve match")
