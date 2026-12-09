from pydantic import BaseModel, EmailStr, ConfigDict, field_validator, model_validator
from typing import Optional, Any
import json

class UserBase(BaseModel):
    email: EmailStr
    full_name: str

class UserCreate(UserBase):
    password: str

    @field_validator("full_name")
    @classmethod
    def _full_name_not_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("full_name cannot be empty.")
        return value.strip()

    @field_validator("password")
    @classmethod
    def _password_min_length(cls, value: str) -> str:
        if not value or len(value) < 6:
            raise ValueError("Password must be at least 6 characters long.")
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 bytes.")
        return value

class UserLogin(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None

class LogoutResponse(BaseModel):
    message: str

class UserResponse(UserBase):
    user_id: int
    phone: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class Token(BaseModel):
    access_token: str
    token_type: str

class StudentProfileBase(BaseModel):
    college: Optional[str] = None
    degree: Optional[str] = None
    branch: Optional[str] = None
    graduation_year: Optional[int] = None
    skills: Optional[str] = None

    @field_validator("graduation_year")
    @classmethod
    def _validate_grad_year(cls, value: Optional[int]) -> Optional[int]:
        if value is not None and (value < 1950 or value > 2100):
            raise ValueError("graduation_year must be between 1950 and 2100.")
        return value

class StudentProfileUpdate(StudentProfileBase):
    pass

class StudentProfileResponse(StudentProfileBase):
    Profile_id: int
    user_id: int

    model_config = ConfigDict(from_attributes=True)

class ResumeResponse(BaseModel):
    resume_id: int
    user_id: int
    file_name: str
    file_type: Optional[str] = None
    uploaded_at: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ResumeTextResponse(BaseModel):
    resume_id: int
    file_name: str
    file_type: Optional[str] = None
    extracted_text: str
    character_count: int


# Job Role schemas
def _parse_skills_text(raw_skills: Optional[str]) -> list[str]:
    if not raw_skills or not raw_skills.strip():
        return []
    raw = raw_skills.strip()
    if raw.startswith("["):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return list(dict.fromkeys(str(x).strip() for x in parsed if str(x).strip()))
        except json.JSONDecodeError:
            pass
    return list(dict.fromkeys(p.strip() for p in raw.replace("\n", ",").split(",") if p.strip()))


class JobRoleBase(BaseModel):
    job_title: str
    company: Optional[str] = None
    job_description: str
    required_skills: Optional[str] = None

    @field_validator("job_title", "job_description")
    @classmethod
    def _must_not_be_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Field cannot be empty or whitespace-only.")
        return value.strip()

    @field_validator("job_title")
    @classmethod
    def _title_max_len(cls, value: str) -> str:
        if len(value) > 200:
            raise ValueError("job_title must not exceed 200 characters.")
        return value

    @field_validator("job_description")
    @classmethod
    def _desc_max_len(cls, value: str) -> str:
        if len(value) > 20000:
            raise ValueError("job_description must not exceed 20000 characters.")
        return value


class JobRoleCreate(JobRoleBase):
    pass


class JobRoleUpdate(BaseModel):
    job_title: Optional[str] = None
    company: Optional[str] = None
    job_description: Optional[str] = None
    required_skills: Optional[str] = None

    @field_validator("job_title", "job_description")
    @classmethod
    def _optional_must_not_be_blank(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not value.strip():
            raise ValueError("Field cannot be empty or whitespace-only.")
        return value.strip() if value is not None else None


class JobRoleResponse(JobRoleBase):
    job_id: int
    user_id: Optional[int] = None
    required_skills_list: list[str] = []
    is_catalog: bool = False
    created_at: Optional[str] = None

    @model_validator(mode="after")
    def _populate_derived(self) -> "JobRoleResponse":
        if not self.required_skills_list and self.required_skills:
            self.required_skills_list = _parse_skills_text(self.required_skills)
        self.is_catalog = self.user_id is None
        return self

    model_config = ConfigDict(from_attributes=True)


# Resume Analysis schemas
class SkillGapItem(BaseModel):
    gap_id: Optional[int] = None
    skill_name: str
    status: str  # 'matched', 'missing', 'partial'
    priority: Optional[str] = None  # 'high', 'medium', 'low'
    evidence: Optional[str] = None
    explanation: Optional[str] = None
    is_required: Optional[bool] = None
    category: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ScoreComponentItem(BaseModel):
    name: str
    score: float
    weight: float
    explanation: str
    details: list[str] = []


class ResumeExtractionApiResponse(BaseModel):
    resume_id: int
    file_name: str
    technical_skills: list[dict[str, Any]] = []
    soft_skills: list[dict[str, Any]] = []
    tools_technologies: list[dict[str, Any]] = []
    education: list[dict[str, Any]] = []
    work_experience: list[dict[str, Any]] = []
    internships: list[dict[str, Any]] = []
    projects: list[dict[str, Any]] = []
    certifications: list[dict[str, Any]] = []
    missing_information: list[str] = []
    extraction_notes: Optional[str] = None


class JobDescriptionAnalysisApiResponse(BaseModel):
    job_id: int
    job_title: str
    company_summary: Optional[str] = None
    extracted_required_skills: list[str] = []
    experience_level: str = "Not specified"
    key_responsibilities: list[str] = []
    required_technical_skills: list[dict[str, Any]] = []
    preferred_technical_skills: list[dict[str, Any]] = []
    soft_skills: list[dict[str, Any]] = []
    education_requirements: list[dict[str, Any]] = []
    experience_requirements: list[dict[str, Any]] = []
    responsibilities: list[dict[str, Any]] = []
    tools_technologies: list[dict[str, Any]] = []
    important_qualifications: list[dict[str, Any]] = []
    missing_information: list[str] = []
    analysis_notes: Optional[str] = None


class ResumeAnalysisResponse(BaseModel):
    analysis_id: int
    resume_id: int
    job_id: int
    resume_file_name: Optional[str] = None
    job_title: Optional[str] = None
    match_score: Optional[float] = None
    skill_match_score: Optional[float] = None
    technical_skill_score: Optional[float] = None
    qualification_score: Optional[float] = None
    experience_score: Optional[float] = None
    components: list[ScoreComponentItem] = []
    strengths: Optional[str] = None
    weaknesses: Optional[str] = None
    suggestions: Optional[str] = None
    skill_gaps: list[SkillGapItem] = []
    analyzed_at: Optional[str] = None
    disclaimer: Optional[str] = None
    evaluation_method: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# Learning Roadmap schemas
class StudentProgressUpdate(BaseModel):
    status: str

class RoadmapStepResponse(BaseModel):
    roadmap_id: int
    user_id: int
    job_id: Optional[int] = None
    skill_name: str
    resource: Optional[str] = None
    learning_objective: Optional[str] = None
    estimated_duration_hours: Optional[float] = None
    resources: list[dict[str, Any]] = []
    prerequisites: list[str] = []
    step_order: Optional[int] = None
    status: str
    created_at: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# Interview Practice schemas
class InterviewQuestionRequest(BaseModel):
    job_id: int
    resume_id: Optional[int] = None
    num_questions: int = 5
    categories: Optional[list[str]] = None  # ['Technical', 'Behavioral', 'Situational']
    difficulty_mix: Optional[dict] = None

    @field_validator("num_questions")
    @classmethod
    def _validate_num_questions(cls, value: int) -> int:
        if value < 1 or value > 15:
            raise ValueError("num_questions must be between 1 and 15.")
        return value


class InterviewQuestionItem(BaseModel):
    interview_id: Optional[int] = None
    question: str
    category: str = "Technical"
    difficulty: str = "Medium"
    expected_points: list[str] = []
    skill_tags: list[str] = []
    follow_up_hints: list[str] = []


class InterviewQuestionsResponse(BaseModel):
    questions: list[InterviewQuestionItem]
    job_id: Optional[int] = None
    job_title: str
    total_questions: int = 0
    categories_covered: list[str] = []
    disclaimer: Optional[str] = None


class InterviewAnswerRequest(BaseModel):
    interview_id: Optional[int] = None
    job_id: Optional[int] = None
    question: str
    answer: str
    job_title: str = "Target Role"
    category: str = "Technical"
    expected_points: Optional[list[str]] = None

    @field_validator("question", "answer")
    @classmethod
    def _must_not_be_empty(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Field cannot be empty or whitespace-only.")
        stripped = value.strip()
        if len(stripped) > 10000:
            raise ValueError("Input must not exceed 10000 characters.")
        return stripped


class InterviewRubricBreakdownItem(BaseModel):
    technical_accuracy: float
    concept_coverage: float
    depth_and_tradeoffs: float
    clarity_and_structure: float


class InterviewConceptAssessmentItem(BaseModel):
    concept: str
    status: str  # 'covered' | 'partial' | 'missing'
    evidence: str = ""


class InterviewEvaluationResponse(BaseModel):
    interview_id: Optional[int] = None
    score: float  # 0-100
    feedback: str
    strengths: list[str] = []
    missing_concepts: list[str] = []
    improvements: list[str] = []
    improvement_suggestions: list[str] = []
    rubric_breakdown: Optional[InterviewRubricBreakdownItem] = None
    concept_assessments: list[InterviewConceptAssessmentItem] = []
    disclaimer: Optional[str] = None


class InterviewPracticeResponse(BaseModel):
    interview_id: int
    user_id: int
    job_id: Optional[int] = None
    job_title: Optional[str] = None
    question: str
    answer: Optional[str] = None
    feedback: Optional[str] = None
    strengths: list[str] = []
    missing_concepts: list[str] = []
    improvement_suggestions: list[str] = []
    rubric_breakdown: Optional[InterviewRubricBreakdownItem] = None
    concept_assessments: list[InterviewConceptAssessmentItem] = []
    score: Optional[float] = None
    created_at: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# Student progress activity schemas
class StudentProgressCreate(BaseModel):
    activity_type: str
    description: Optional[str] = None
    progress_value: Optional[float] = None

    @field_validator("activity_type")
    @classmethod
    def _activity_not_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("activity_type cannot be empty.")
        return value.strip()


class StudentProgressResponse(BaseModel):
    progress_id: int
    user_id: int
    activity_type: str
    description: Optional[str] = None
    progress_value: Optional[float] = None
    recorded_at: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class StudentProgressSummaryResponse(BaseModel):
    user_id: int
    resumes_count: int
    analyses_count: int
    latest_readiness_score: Optional[float] = None
    average_readiness_score: Optional[float] = None
    skills_matched_count: int
    skills_partial_count: int
    skills_missing_count: int
    roadmap_total_steps: int
    roadmap_completed_steps: int
    roadmap_in_progress_steps: int
    roadmap_pending_steps: int
    roadmap_completion_percentage: float
    interview_questions_total: int
    interview_questions_answered: int
    average_interview_score: Optional[float] = None
    latest_interview_score: Optional[float] = None
    recent_activities: list[StudentProgressResponse] = []
