from typing import List, Optional
from pydantic import BaseModel, Field, validator, field_validator

class ResumeAnalysisRequest(BaseModel):
    resume_text: str = Field(..., description="Extracted plain text of candidate resume")
    provider_override: Optional[str] = Field(None, description="Optional provider override (groq, gemini, openrouter)")

class ResumeAnalysisResponse(BaseModel):
    candidate_profile: str
    professional_summary: str
    technical_skills: List[str]
    soft_skills: List[str]
    education: List[str]
    work_experience: List[str]
    internships: List[str]
    projects: List[str]
    certifications: List[str]
    achievements: List[str]
    missing_or_unclear_information: List[str]
    evidence_based_observations: List[str]
    raw_analysis_text: str


class JobAnalysisRequest(BaseModel):
    """Day 1 - Legacy request model for AIService.analyze_job_description (unchanged)."""
    job_description: str = Field(..., description="Job description text")
    job_title: str = Field(..., description="Title of the job role")
    provider_override: Optional[str] = Field(None, description="Optional provider override")


class JobDescriptionAnalysisRequest(BaseModel):
    """Day 3 - Job description analysis request with input validation."""
    job_description_text: str = Field(..., description="Extracted plain text of job description")
    provider_override: Optional[str] = Field(None, description="Optional provider override (groq, gemini, openrouter)")

    @field_validator("job_description_text", mode="before")
    @classmethod
    def _reject_empty_job_description_text(cls, v):
        """Reject empty or whitespace-only job description text at the schema level."""
        if v is None:
            return v
        if isinstance(v, str) and not v.strip():
            raise ValueError("Job description text cannot be empty or whitespace-only.")
        return v


class JobAnalysisResponse(BaseModel):
    """Job analysis response - supports both legacy (Day 1) and new (Day 3) fields."""
    # Legacy fields (Day 1 - for AIService.analyze_job_description backward compatibility)
    job_title: Optional[str] = Field(default=None, description="Job title")
    company_summary: Optional[str] = Field(default=None, description="Company summary")
    extracted_required_skills: List[str] = Field(default_factory=list, description="Required skills")
    experience_level: str = Field(default="Not specified", description="Experience level")
    key_responsibilities: List[str] = Field(default_factory=list, description="Key responsibilities")

    # Day 3 - Enhanced job analysis fields
    required_technical_skills: List["JobSkillEvidence"] = Field(default_factory=list, description="Required technical skills with evidence")
    preferred_technical_skills: List["JobSkillEvidence"] = Field(default_factory=list, description="Preferred/nice-to-have technical skills with evidence")
    soft_skills: List["JobSkillEvidence"] = Field(default_factory=list, description="Required soft skills with evidence")
    education_requirements: List["JobEducationRequirement"] = Field(default_factory=list, description="Education requirements with evidence")
    experience_requirements: List["JobExperienceRequirement"] = Field(default_factory=list, description="Experience requirements with evidence")
    responsibilities: List["JobResponsibility"] = Field(default_factory=list, description="Job responsibilities with evidence")
    tools_technologies: List["JobSkillEvidence"] = Field(default_factory=list, description="Required tools and technologies with evidence")
    important_qualifications: List["JobQualification"] = Field(default_factory=list, description="Important qualifications (certifications, clearances, etc.)")
    missing_information: List[str] = Field(default_factory=list, description="Clearly missing or unclear information")
    analysis_notes: Optional[str] = Field(default=None, description="Notes about analysis quality or limitations")

class SkillMatchingRequest(BaseModel):
    candidate_skills: List[str]
    required_skills: List[str]
    provider_override: Optional[str] = Field(None, description="Optional provider override")

class SkillGapItem(BaseModel):
    skill_name: str
    status: str = Field(..., description="'matched', 'missing', or 'partial'")
    priority: str = Field(..., description="'high', 'medium', or 'low'")

class SkillMatchingResponse(BaseModel):
    match_score: float = Field(..., description="Match score percentage from 0 to 100")
    strengths: List[str]
    weaknesses: List[str]
    skill_gaps: List[SkillGapItem]

class CareerReadinessRequest(BaseModel):
    resume_text: str
    job_description: str
    job_title: str
    provider_override: Optional[str] = None

class CareerReadinessResponse(BaseModel):
    readiness_score: float = Field(..., description="Readiness score from 0 to 100")
    overall_assessment: str
    strengths: List[str]
    weaknesses: List[str]
    suggestions: List[str]
    skill_gaps: List[SkillGapItem]

class LearningRoadmapRequest(BaseModel):
    missing_skills: List[str]
    job_title: str
    provider_override: Optional[str] = None

class RoadmapStep(BaseModel):
    skill_name: str
    step_order: int
    resource: str
    status: str = "pending"

class LearningRoadmapResponse(BaseModel):
    job_title: str
    roadmap_steps: List[RoadmapStep]

class InterviewQuestionsRequest(BaseModel):
    job_title: str
    job_description: str
    candidate_skills: List[str]
    num_questions: int = Field(5, description="Number of interview questions to generate")
    provider_override: Optional[str] = None

class InterviewQuestionItem(BaseModel):
    question_id: int
    question: str
    category: str = Field(..., description="Technical, Behavioral, or Situational")
    evaluation_criteria: List[str]

class InterviewQuestionsResponse(BaseModel):
    questions: List[InterviewQuestionItem]

class InterviewEvaluationRequest(BaseModel):
    question: str
    candidate_answer: str
    job_title: str
    provider_override: Optional[str] = None

class InterviewEvaluationResponse(BaseModel):
    score: float = Field(..., description="Score from 0 to 100")
    feedback: str
    strengths: List[str]
    improvements: List[str]


# ===== Resume Extraction Schemas (Day 2) =====

class SkillEvidence(BaseModel):
    """A skill with supporting evidence from the resume."""
    skill_name: str = Field(..., description="Name of the skill")
    evidence: Optional[str] = Field(None, description="Supporting text from resume")
    category: str = Field(default="technical", description="Category: 'technical', 'soft', 'tool', 'technology'")


class EducationEntry(BaseModel):
    """Educational qualification entry."""
    degree: str = Field(..., description="Degree name (e.g., 'B.Tech in Computer Science')")
    institution: Optional[str] = Field(None, description="Institution name")
    graduation_year: Optional[int] = Field(None, description="Year of graduation")
    details: Optional[str] = Field(None, description="Additional details (honors, GPA, etc.)")


class ExperienceEntry(BaseModel):
    """Work or internship experience entry."""
    title: str = Field(..., description="Job/internship title")
    company: str = Field(..., description="Company/organization name")
    start_date: Optional[str] = Field(None, description="Start date (YYYY-MM or YYYY)")
    end_date: Optional[str] = Field(None, description="End date (YYYY-MM, YYYY, or 'Present')")
    is_internship: bool = Field(default=False, description="True if internship, False if full-time")
    description: Optional[str] = Field(None, description="Role description and achievements")
    technologies: List[str] = Field(default_factory=list, description="Technologies used")


class ProjectEntry(BaseModel):
    """Project entry."""
    name: str = Field(..., description="Project name")
    description: Optional[str] = Field(None, description="Project description")
    technologies: List[str] = Field(default_factory=list, description="Technologies used")
    role: Optional[str] = Field(None, description="Candidate's role in project")
    link: Optional[str] = Field(None, description="Project URL (GitHub, live demo, etc.)")


class CertificationEntry(BaseModel):
    """Certification entry."""
    name: str = Field(..., description="Certification name")
    issuer: Optional[str] = Field(None, description="Issuing organization")
    date_obtained: Optional[str] = Field(None, description="Date obtained (YYYY-MM or YYYY)")
    expiry_date: Optional[str] = Field(None, description="Expiry date if applicable")
    credential_id: Optional[str] = Field(None, description="Credential ID or verification URL")


class ResumeExtractionRequest(BaseModel):
    resume_text: str = Field(..., description="Extracted plain text of candidate resume", min_length=1)
    provider_override: Optional[str] = Field(None, description="Optional provider override (groq, gemini, openrouter)")


class ResumeExtractionResponse(BaseModel):
    """Structured response for resume information extraction."""
    technical_skills: List[SkillEvidence] = Field(default_factory=list, description="Technical skills with evidence")
    soft_skills: List[SkillEvidence] = Field(default_factory=list, description="Soft skills with evidence")
    tools_technologies: List[SkillEvidence] = Field(default_factory=list, description="Tools and technologies with evidence")
    education: List[EducationEntry] = Field(default_factory=list, description="Educational qualifications")
    work_experience: List[ExperienceEntry] = Field(default_factory=list, description="Full-time work experience")
    internships: List[ExperienceEntry] = Field(default_factory=list, description="Internship experience")
    projects: List[ProjectEntry] = Field(default_factory=list, description="Projects")
    certifications: List[CertificationEntry] = Field(default_factory=list, description="Certifications")
    missing_information: List[str] = Field(default_factory=list, description="Clearly missing or unclear information")
    extraction_notes: Optional[str] = Field(None, description="Notes about extraction quality or limitations")


# ===== Job Analysis Schemas (Day 3) =====

class JobSkillEvidence(BaseModel):
    """A skill requirement with supporting evidence from the job description."""
    skill_name: str = Field(..., description="Name of the required/preferred skill")
    evidence: Optional[str] = Field(None, description="Supporting text from job description")
    is_required: bool = Field(default=True, description="True if required, False if preferred/nice-to-have")
    category: str = Field(default="technical", description="Category: 'technical', 'soft', 'tool', 'technology'")


class JobEducationRequirement(BaseModel):
    """Education requirement from job description."""
    degree: str = Field(..., description="Required degree (e.g., 'Bachelor\'s in Computer Science')")
    is_required: bool = Field(default=True, description="True if required, False if preferred")
    field_of_study: Optional[str] = Field(None, description="Specific field of study")
    evidence: Optional[str] = Field(None, description="Supporting text from job description")


class JobExperienceRequirement(BaseModel):
    """Experience requirement from job description."""
    years_required: Optional[int] = Field(default=None, description="Minimum years of experience required", ge=0)
    years_preferred: Optional[int] = Field(default=None, description="Preferred years of experience", ge=0)
    is_required: bool = Field(default=True, description="True if required, False if preferred")
    description: Optional[str] = Field(None, description="Description of required experience")
    evidence: Optional[str] = Field(None, description="Supporting text from job description")


class JobResponsibility(BaseModel):
    """Job responsibility from job description."""
    description: str = Field(..., description="Responsibility description")
    evidence: Optional[str] = Field(None, description="Supporting text from job description")
    category: Optional[str] = Field(None, description="Category: 'core', 'leadership', 'technical', etc.")


class JobQualification(BaseModel):
    """Important qualification from job description."""
    name: str = Field(..., description="Qualification name (e.g., 'AWS Certification', 'Security Clearance')")
    is_required: bool = Field(default=True, description="True if required, False if preferred")
    evidence: Optional[str] = Field(None, description="Supporting text from job description")


class JobAnalysisRequest(BaseModel):
    job_description_text: str = Field(..., description="Extracted plain text of job description")
    provider_override: Optional[str] = Field(None, description="Optional provider override (groq, gemini, openrouter)")

    @validator("job_description_text", pre=True)
    @classmethod
    def _reject_empty_job_description_text(cls, v):
        """Reject empty or whitespace-only job description text at the schema level."""
        if v is None:
            return v
        if isinstance(v, str) and not v.strip():
            raise ValueError("Job description text cannot be empty or whitespace-only.")
        return v
