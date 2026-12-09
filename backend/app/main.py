from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Form, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from .database import engine, get_db, SHOULD_AUTO_CREATE_TABLES
from .database_base import Base
from . import models, schemas, auth
from .dependencies import get_current_user
from .ai.exceptions import (
    AIError,
    AuthenticationError as AIAuthenticationError,
    RateLimitError as AIRateLimitError,
    TimeoutError as AITimeoutError,
    NetworkError as AINetworkError,
    MalformedResponseError as AIMalformedResponseError,
    ProviderError as AIProviderError,
)
from .services.file_service import (
    save_upload_file,
    delete_file,
    read_and_extract_resume_text,
    ResumeExtractionError,
    DELETED_FILE_MARKER,
)
from .services.job_service import (
    list_available_job_roles,
    get_accessible_job_role,
    create_or_reuse_job_role,
)
from .services.persistence_service import (
    upsert_resume_analysis,
    replace_learning_roadmap,
    roadmap_model_to_schema,
    build_analysis_response,
    serialize_interview_feedback,
    interview_model_to_schema,
)
from .services.progress_service import (
    record_progress_activity,
    compute_roadmap_completion,
    compute_student_progress_summary,
)
from .services.ai_integration import get_ai_service, AIIntegrationService
from typing import Optional
import json
import os
import datetime
import logging
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Table creation is opt-in for PostgreSQL/Neon and stays on for local SQLite.
    # Neon schema changes are applied deliberately, never implicitly at boot.
    if SHOULD_AUTO_CREATE_TABLES:
        Base.metadata.create_all(bind=engine)
    else:
        logger.info("Skipping create_all: automatic table creation is disabled for this database.")
    yield


app = FastAPI(title="Skillora API", version="1.0.0", lifespan=lifespan)

_DEV_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


def _normalize_origin(raw: str, require_https: bool = False) -> Optional[str]:
    candidate = (raw or "").strip().strip('"').strip("'").rstrip("/")
    if not candidate or candidate == "*" or candidate.startswith("MY_"):
        return None
    parsed = urlparse(candidate)
    allowed_schemes = ("https",) if require_https else ("http", "https")
    if parsed.scheme in allowed_schemes and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return None


def resolve_cors_origins() -> list[str]:
    """Resolve explicit CORS allowed origins without wildcards."""
    in_prod = auth.is_production_environment()
    origins: list[str] = []
    for var in ("CORS_ORIGINS", "ALLOWED_ORIGINS"):
        raw_list = os.getenv(var, "")
        for item in raw_list.split(","):
            norm = _normalize_origin(item, require_https=in_prod)
            if norm and norm not in origins:
                origins.append(norm)

    for var in ("FRONTEND_URL", "APP_URL"):
        norm = _normalize_origin(os.getenv(var, ""), require_https=in_prod)
        if norm and norm not in origins:
            origins.append(norm)

    if not origins and not in_prod:
        return list(_DEV_CORS_ORIGINS)
    if not origins and in_prod:
        logger.warning("No production CORS origins configured (CORS_ORIGINS / FRONTEND_URL / APP_URL).")
    return origins


app.add_middleware(
    CORSMiddleware,
    allow_origins=resolve_cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


# ---------------------------------------------------------------------------
# Exception Handlers
# ---------------------------------------------------------------------------

@app.exception_handler(ResumeExtractionError)
async def resume_extraction_exception_handler(
    _request: Request, exc: ResumeExtractionError
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": str(exc)},
    )


@app.exception_handler(AIRateLimitError)
async def ai_rate_limit_exception_handler(
    _request: Request, exc: AIRateLimitError
) -> JSONResponse:
    logger.warning("AI provider rate limit exceeded: %s", type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={"detail": "AI provider rate limit reached. Please wait a moment and try again."},
    )


@app.exception_handler(AITimeoutError)
async def ai_timeout_exception_handler(
    _request: Request, exc: AITimeoutError
) -> JSONResponse:
    logger.warning("AI provider request timed out: %s", type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        content={"detail": "The AI request timed out. Please try again."},
    )


@app.exception_handler(AINetworkError)
async def ai_network_exception_handler(
    _request: Request, exc: AINetworkError
) -> JSONResponse:
    logger.error("AI provider network error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "AI service is temporarily unavailable due to a network error."},
    )


@app.exception_handler(AIAuthenticationError)
async def ai_auth_exception_handler(
    _request: Request, exc: AIAuthenticationError
) -> JSONResponse:
    logger.error("AI provider authentication failure: %s", type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "AI service configuration error. Please contact the administrator."},
    )


@app.exception_handler(AIMalformedResponseError)
async def ai_malformed_exception_handler(
    _request: Request, exc: AIMalformedResponseError
) -> JSONResponse:
    logger.warning("AI provider returned malformed response: %s", type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"detail": "AI service returned an invalid response. Please try again."},
    )


@app.exception_handler(AIProviderError)
async def ai_provider_exception_handler(
    _request: Request, exc: AIProviderError
) -> JSONResponse:
    logger.error("AI provider error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"detail": "AI provider error occurred while processing your request."},
    )


@app.exception_handler(AIError)
async def ai_generic_exception_handler(
    _request: Request, exc: AIError
) -> JSONResponse:
    logger.error("Unhandled AI error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"detail": "AI service error occurred while processing your request."},
    )


# ---------------------------------------------------------------------------
# Internal Helpers
# ---------------------------------------------------------------------------

def _get_or_create_profile(db: Session, user_id: int) -> models.StudentProfile:
    profile = (
        db.query(models.StudentProfile)
        .filter(models.StudentProfile.user_id == user_id)
        .first()
    )
    if profile is None:
        profile = models.StudentProfile(user_id=user_id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def _get_owned_resume(db: Session, resume_id: int, user_id: int) -> models.Resume:
    resume = (
        db.query(models.Resume)
        .filter(
            models.Resume.resume_id == resume_id,
            models.Resume.user_id == user_id,
        )
        .first()
    )
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )
    return resume


def _get_owned_analysis(db: Session, analysis_id: int, user_id: int) -> models.ResumeAnalysis:
    analysis = (
        db.query(models.ResumeAnalysis)
        .join(models.Resume, models.Resume.resume_id == models.ResumeAnalysis.resume_id)
        .filter(
            models.ResumeAnalysis.analysis_id == analysis_id,
            models.Resume.user_id == user_id,
        )
        .first()
    )
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis not found",
        )
    return analysis


def _dump_list(items: list) -> list[dict]:
    return [item.model_dump() if hasattr(item, "model_dump") else dict(item) for item in (items or [])]


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health_check():
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Authentication & Profile
# ---------------------------------------------------------------------------

@app.post("/api/auth/register", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    existing_user = db.query(models.User).filter(models.User.email == user.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )
    new_user = models.User(
        email=user.email,
        full_name=user.full_name,
        password_hash=auth.hash_password(user.password),
    )
    db.add(new_user)
    db.flush()

    profile = models.StudentProfile(user_id=new_user.user_id)
    db.add(profile)
    db.commit()
    db.refresh(new_user)
    return new_user


def _authenticate_and_create_token(user_credentials: schemas.UserLogin, db: Session) -> schemas.Token:
    user = db.query(models.User).filter(models.User.email == user_credentials.email).first()
    if not user or not auth.verify_password(user_credentials.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = auth.create_access_token(data={"sub": user.email})
    return schemas.Token(access_token=access_token, token_type="bearer")


@app.post("/api/auth/token", response_model=schemas.Token)
def login_for_access_token(user_credentials: schemas.UserLogin, db: Session = Depends(get_db)):
    return _authenticate_and_create_token(user_credentials, db)


@app.post("/api/auth/login", response_model=schemas.Token)
def login_user(user_credentials: schemas.UserLogin, db: Session = Depends(get_db)):
    return _authenticate_and_create_token(user_credentials, db)


@app.get("/api/auth/me", response_model=schemas.UserResponse)
def get_current_user_info(current_user: models.User = Depends(get_current_user)):
    return current_user


@app.post("/api/auth/logout", response_model=schemas.LogoutResponse)
def logout_user(_current_user: models.User = Depends(get_current_user)):
    return schemas.LogoutResponse(message="Successfully logged out")


@app.get("/api/profile", response_model=schemas.StudentProfileResponse)
def get_my_profile(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _get_or_create_profile(db, current_user.user_id)


@app.put("/api/profile", response_model=schemas.StudentProfileResponse)
def update_my_profile(
    profile_update: schemas.StudentProfileUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, current_user.user_id)
    for field, value in profile_update.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    record_progress_activity(
        db,
        current_user.user_id,
        "profile_updated",
        "Updated student profile",
    )
    return profile


@app.get("/api/profile/{user_id}", response_model=schemas.StudentProfileResponse)
def get_profile_by_user_id(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this profile",
        )
    return _get_or_create_profile(db, user_id)


@app.put("/api/profile/{user_id}", response_model=schemas.StudentProfileResponse)
def update_profile_by_user_id(
    user_id: int,
    profile_update: schemas.StudentProfileUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this profile",
        )
    profile = _get_or_create_profile(db, user_id)
    for field, value in profile_update.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    record_progress_activity(
        db,
        current_user.user_id,
        "profile_updated",
        "Updated student profile",
    )
    return profile


# ---------------------------------------------------------------------------
# Resumes
# ---------------------------------------------------------------------------

@app.post("/api/resumes/upload", response_model=schemas.ResumeResponse, status_code=status.HTTP_201_CREATED)
def upload_resume(
    file: UploadFile = File(...),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    safe_name, stored_path, file_type = save_upload_file(file)
    resume = models.Resume(
        user_id=current_user.user_id,
        file_name=safe_name,
        file_path=stored_path,
        file_type=file_type,
        uploaded_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    record_progress_activity(
        db,
        current_user.user_id,
        "resume_uploaded",
        f"Uploaded resume {safe_name}",
    )
    return resume


@app.get("/api/resumes", response_model=list[schemas.ResumeResponse])
def list_resumes(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(models.Resume)
        .filter(models.Resume.user_id == current_user.user_id)
        .order_by(models.Resume.resume_id.desc())
        .all()
    )


@app.get("/api/resumes/{resume_id}", response_model=schemas.ResumeResponse)
def get_resume(
    resume_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _get_owned_resume(db, resume_id, current_user.user_id)


@app.get("/api/resumes/{resume_id}/text", response_model=schemas.ResumeTextResponse)
def get_resume_text(
    resume_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = _get_owned_resume(db, resume_id, current_user.user_id)
    extracted_text = read_and_extract_resume_text(resume.file_path, resume.file_type)
    return schemas.ResumeTextResponse(
        resume_id=resume.resume_id,
        file_name=resume.file_name,
        file_type=resume.file_type,
        extracted_text=extracted_text,
        character_count=len(extracted_text),
    )


@app.delete("/api/resumes/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = _get_owned_resume(db, resume_id, current_user.user_id)
    delete_file(resume.file_path)
    db.delete(resume)
    db.commit()
    return None


# ---------------------------------------------------------------------------
# Job Roles
# ---------------------------------------------------------------------------

@app.get("/api/jobs", response_model=list[schemas.JobRoleResponse])
def list_jobs(
    q: Optional[str] = Query(None),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_available_job_roles(db, current_user.user_id, search=q)


@app.get("/api/jobs/{job_id}", response_model=schemas.JobRoleResponse)
def get_job(
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job role not found",
        )
    return job


@app.post("/api/jobs", response_model=schemas.JobRoleResponse, status_code=status.HTTP_201_CREATED)
def create_job(
    job_data: schemas.JobRoleCreate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job, _created = create_or_reuse_job_role(db, current_user.user_id, job_data)
    return job


@app.put("/api/jobs/{job_id}", response_model=schemas.JobRoleResponse)
def update_job(
    job_id: int,
    job_update: schemas.JobRoleUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(models.JobRole).filter(models.JobRole.job_id == job_id).first()
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job role not found",
        )
    if job.user_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Catalog job roles cannot be modified",
        )
    if job.user_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job role not found",
        )
    for field, value in job_update.model_dump(exclude_unset=True).items():
        setattr(job, field, value)
    db.commit()
    db.refresh(job)
    return job


@app.delete("/api/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(models.JobRole).filter(models.JobRole.job_id == job_id).first()
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job role not found",
        )
    if job.user_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Catalog job roles cannot be deleted",
        )
    if job.user_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job role not found",
        )
    db.delete(job)
    db.commit()
    return None


# ---------------------------------------------------------------------------
# AI Analysis & Skill Gaps
# ---------------------------------------------------------------------------

@app.post("/api/analysis/resume/{resume_id}", response_model=schemas.ResumeExtractionApiResponse)
def analyze_resume_endpoint(
    resume_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service),
):
    resume = _get_owned_resume(db, resume_id, current_user.user_id)
    extraction = ai_service.analyze_resume(resume_id, current_user.user_id)
    return schemas.ResumeExtractionApiResponse(
        resume_id=resume.resume_id,
        file_name=resume.file_name,
        technical_skills=_dump_list(extraction.technical_skills),
        soft_skills=_dump_list(extraction.soft_skills),
        tools_technologies=_dump_list(extraction.tools_technologies),
        education=_dump_list(extraction.education),
        work_experience=_dump_list(extraction.work_experience),
        internships=_dump_list(extraction.internships),
        projects=_dump_list(extraction.projects),
        certifications=_dump_list(extraction.certifications),
        missing_information=list(extraction.missing_information or []),
        extraction_notes=extraction.extraction_notes,
    )


@app.post("/api/analysis/job/{job_id}", response_model=schemas.JobDescriptionAnalysisApiResponse)
def analyze_job_endpoint(
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service),
):
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job role not found",
        )
    job_analysis = ai_service.analyze_job_description(job_id, current_user.user_id)
    return schemas.JobDescriptionAnalysisApiResponse(
        job_id=job.job_id,
        job_title=job_analysis.job_title or job.job_title,
        company_summary=job_analysis.company_summary,
        extracted_required_skills=list(job_analysis.extracted_required_skills or []),
        experience_level=job_analysis.experience_level,
        key_responsibilities=list(job_analysis.key_responsibilities or []),
        required_technical_skills=_dump_list(job_analysis.required_technical_skills),
        preferred_technical_skills=_dump_list(job_analysis.preferred_technical_skills),
        soft_skills=_dump_list(job_analysis.soft_skills),
        education_requirements=_dump_list(job_analysis.education_requirements),
        experience_requirements=_dump_list(job_analysis.experience_requirements),
        responsibilities=_dump_list(job_analysis.responsibilities),
        tools_technologies=_dump_list(job_analysis.tools_technologies),
        important_qualifications=_dump_list(job_analysis.important_qualifications),
        missing_information=list(job_analysis.missing_information or []),
        analysis_notes=job_analysis.analysis_notes,
    )


@app.post("/api/analysis/match/{resume_id}/{job_id}", response_model=schemas.ResumeAnalysisResponse)
def match_resume_job_endpoint(
    resume_id: int,
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service),
):
    resume = _get_owned_resume(db, resume_id, current_user.user_id)
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job role not found",
        )

    skill_match = ai_service.match_resume_to_job(resume_id, job_id, current_user.user_id)
    analysis, gap_items = upsert_resume_analysis(
        db,
        resume_id=resume.resume_id,
        job_id=job.job_id,
        match_score=skill_match.match_score,
        strengths=skill_match.strengths,
        weaknesses=skill_match.weaknesses,
        suggestions=skill_match.recommendations,
        skill_evaluations=skill_match.skill_evaluations,
    )
    return schemas.ResumeAnalysisResponse(
        analysis_id=analysis.analysis_id,
        resume_id=analysis.resume_id,
        job_id=analysis.job_id,
        resume_file_name=resume.file_name,
        job_title=job.job_title,
        match_score=analysis.match_score,
        skill_match_score=skill_match.match_score,
        strengths=analysis.strengths,
        weaknesses=analysis.weaknesses,
        suggestions=analysis.suggestions,
        skill_gaps=gap_items,
        analyzed_at=analysis.analyzed_at,
    )


def _persist_readiness_result(
    db: Session,
    user_id: int,
    resume: models.Resume,
    job: models.JobRole,
    result: dict,
) -> schemas.ResumeAnalysisResponse:
    skill_match = result["skill_match"]
    career_score = result["career_score"]

    analysis, gap_items = upsert_resume_analysis(
        db,
        resume_id=resume.resume_id,
        job_id=job.job_id,
        match_score=career_score.overall_score,
        strengths=career_score.strengths,
        weaknesses=career_score.weaknesses,
        suggestions=career_score.improvement_suggestions,
        skill_evaluations=skill_match.skill_evaluations,
    )
    record_progress_activity(
        db,
        user_id,
        "readiness_scored",
        f"Career readiness score for {job.job_title}",
        career_score.overall_score,
    )

    components = [
        schemas.ScoreComponentItem(
            name=c.name,
            score=c.score,
            weight=c.weight,
            explanation=c.explanation,
            details=list(c.details or []),
        )
        for c in (career_score.components or [])
    ]

    return schemas.ResumeAnalysisResponse(
        analysis_id=analysis.analysis_id,
        resume_id=analysis.resume_id,
        job_id=analysis.job_id,
        resume_file_name=resume.file_name,
        job_title=job.job_title,
        match_score=analysis.match_score,
        skill_match_score=skill_match.match_score,
        technical_skill_score=career_score.technical_skill_score,
        qualification_score=career_score.qualification_score,
        experience_score=career_score.experience_score,
        components=components,
        strengths=analysis.strengths,
        weaknesses=analysis.weaknesses,
        suggestions=analysis.suggestions,
        skill_gaps=gap_items,
        analyzed_at=analysis.analyzed_at,
        disclaimer=career_score.disclaimer,
        evaluation_method=career_score.evaluation_method,
    )


@app.post("/api/analysis/readiness-upload", response_model=schemas.ResumeAnalysisResponse)
def run_readiness_upload_endpoint(
    file: UploadFile = File(...),
    job_id: int = Form(...),
    resume_id: Optional[int] = Form(None),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service),
):
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job role not found",
        )

    existing_resume: Optional[models.Resume] = None
    if resume_id is not None:
        existing_resume = _get_owned_resume(db, resume_id, current_user.user_id)

    safe_name, stored_path, file_type = save_upload_file(file)
    try:
        resume_text = read_and_extract_resume_text(stored_path, file_type)
        result = ai_service.run_full_analysis_from_text(
            resume_text, job.job_id, current_user.user_id
        )

        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        if existing_resume is None:
            existing_resume = (
                db.query(models.Resume)
                .filter(
                    models.Resume.user_id == current_user.user_id,
                    models.Resume.file_name == safe_name,
                    models.Resume.file_type == file_type,
                )
                .order_by(models.Resume.resume_id.desc())
                .first()
            )

        if existing_resume is not None:
            resume = existing_resume
            resume.file_name = safe_name
            resume.file_type = file_type
            resume.file_path = DELETED_FILE_MARKER
            resume.uploaded_at = now_iso
        else:
            resume = models.Resume(
                user_id=current_user.user_id,
                file_name=safe_name,
                file_path=DELETED_FILE_MARKER,
                file_type=file_type,
                uploaded_at=now_iso,
            )
            db.add(resume)
        db.flush()

        return _persist_readiness_result(db, current_user.user_id, resume, job, result)
    finally:
        delete_file(stored_path)


@app.post("/api/analysis/readiness/{resume_id}/{job_id}", response_model=schemas.ResumeAnalysisResponse)
def run_readiness_analysis_endpoint(
    resume_id: int,
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service),
):
    resume = _get_owned_resume(db, resume_id, current_user.user_id)
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job role not found",
        )

    try:
        result = ai_service.run_full_analysis(resume_id, job_id, current_user.user_id)
        return _persist_readiness_result(db, current_user.user_id, resume, job, result)
    finally:
        if resume.file_path and resume.file_path != DELETED_FILE_MARKER:
            delete_file(resume.file_path)
            resume.file_path = DELETED_FILE_MARKER
            try:
                db.commit()
            except Exception:
                db.rollback()


@app.get("/api/analysis/history", response_model=list[schemas.ResumeAnalysisResponse])
def get_analysis_history(
    resume_id: Optional[int] = Query(None),
    job_id: Optional[int] = Query(None),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(models.ResumeAnalysis)
        .join(models.Resume, models.Resume.resume_id == models.ResumeAnalysis.resume_id)
        .filter(models.Resume.user_id == current_user.user_id)
    )
    if resume_id is not None:
        query = query.filter(models.ResumeAnalysis.resume_id == resume_id)
    if job_id is not None:
        query = query.filter(models.ResumeAnalysis.job_id == job_id)
    analyses = query.order_by(
        models.ResumeAnalysis.analyzed_at.desc(),
        models.ResumeAnalysis.analysis_id.desc(),
    ).all()
    return [build_analysis_response(db, item) for item in analyses]


@app.get("/api/analysis/{analysis_id}", response_model=schemas.ResumeAnalysisResponse)
def get_analysis_detail(
    analysis_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = _get_owned_analysis(db, analysis_id, current_user.user_id)
    return build_analysis_response(db, analysis)


@app.get("/api/analysis/{analysis_id}/skill-gaps", response_model=list[schemas.SkillGapItem])
def get_analysis_skill_gaps(
    analysis_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = _get_owned_analysis(db, analysis_id, current_user.user_id)
    gaps = (
        db.query(models.SkillGap)
        .filter(models.SkillGap.analysis_id == analysis.analysis_id)
        .order_by(models.SkillGap.gap_id.asc())
        .all()
    )
    return [schemas.SkillGapItem.model_validate(g) for g in gaps]


@app.get("/api/skill-gaps", response_model=list[schemas.SkillGapItem])
def get_skill_gaps(
    analysis_id: Optional[int] = Query(None),
    job_id: Optional[int] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(models.SkillGap)
        .join(models.ResumeAnalysis, models.ResumeAnalysis.analysis_id == models.SkillGap.analysis_id)
        .join(models.Resume, models.Resume.resume_id == models.ResumeAnalysis.resume_id)
        .filter(models.Resume.user_id == current_user.user_id)
    )
    if analysis_id is not None:
        query = query.filter(models.SkillGap.analysis_id == analysis_id)
    if job_id is not None:
        query = query.filter(models.ResumeAnalysis.job_id == job_id)
    if status_filter:
        query = query.filter(models.SkillGap.status == status_filter)
    gaps = query.order_by(models.SkillGap.gap_id.asc()).all()
    return [schemas.SkillGapItem.model_validate(g) for g in gaps]


# ---------------------------------------------------------------------------
# Learning Roadmap
# ---------------------------------------------------------------------------

@app.post("/api/roadmap/generate/{resume_id}/{job_id}", response_model=list[schemas.RoadmapStepResponse])
def generate_roadmap_endpoint(
    resume_id: int,
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service),
):
    _get_owned_resume(db, resume_id, current_user.user_id)
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job role not found",
        )

    roadmap_response = ai_service.generate_learning_roadmap(resume_id, job_id, current_user.user_id)
    saved_steps = replace_learning_roadmap(
        db,
        user_id=current_user.user_id,
        job_id=job.job_id,
        roadmap_steps=roadmap_response.roadmap_steps,
    )
    record_progress_activity(
        db,
        current_user.user_id,
        "roadmap_generated",
        f"Generated learning roadmap for {job.job_title}",
        float(len(saved_steps)),
    )
    return [roadmap_model_to_schema(step) for step in saved_steps]


@app.get("/api/roadmap", response_model=list[schemas.RoadmapStepResponse])
def get_my_roadmap(
    job_id: Optional[int] = Query(None),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(models.LearningRoadmap).filter(
        models.LearningRoadmap.user_id == current_user.user_id
    )
    if job_id is not None:
        query = query.filter(models.LearningRoadmap.job_id == job_id)
    steps = query.order_by(
        models.LearningRoadmap.step_order.asc(),
        models.LearningRoadmap.roadmap_id.asc(),
    ).all()
    return [roadmap_model_to_schema(step) for step in steps]


@app.get("/api/roadmap/{user_id}", response_model=list[schemas.RoadmapStepResponse])
def get_roadmap_by_user_id(
    user_id: int,
    job_id: Optional[int] = Query(None),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this roadmap",
        )
    return get_my_roadmap(job_id=job_id, current_user=current_user, db=db)


@app.put("/api/roadmap/step/{roadmap_id}", response_model=schemas.RoadmapStepResponse)
def update_roadmap_step(
    roadmap_id: int,
    payload: schemas.StudentProgressUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.status not in ("pending", "in_progress", "completed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid status. Must be one of: pending, in_progress, completed.",
        )
    step = (
        db.query(models.LearningRoadmap)
        .filter(
            models.LearningRoadmap.roadmap_id == roadmap_id,
            models.LearningRoadmap.user_id == current_user.user_id,
        )
        .first()
    )
    if step is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Roadmap step not found",
        )
    step.status = payload.status
    db.commit()
    db.refresh(step)

    _total, _completed, _in_prog, _pending, pct = compute_roadmap_completion(
        db, current_user.user_id, job_id=step.job_id
    )
    record_progress_activity(
        db,
        current_user.user_id,
        "roadmap_step_updated",
        f"Updated {step.skill_name} to {step.status}",
        pct,
    )
    return roadmap_model_to_schema(step)


# ---------------------------------------------------------------------------
# Interview Practice
# ---------------------------------------------------------------------------

@app.post("/api/interview/questions", response_model=schemas.InterviewQuestionsResponse)
def generate_interview_questions_endpoint(
    payload: schemas.InterviewQuestionRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service),
):
    job = get_accessible_job_role(db, payload.job_id, current_user.user_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job role not found",
        )
    if payload.resume_id is not None:
        _get_owned_resume(db, payload.resume_id, current_user.user_id)

    ai_res = ai_service.generate_interview_questions(
        job_id=payload.job_id,
        user_id=current_user.user_id,
        num_questions=payload.num_questions,
        categories=payload.categories,
        difficulty_mix=payload.difficulty_mix,
        resume_id=payload.resume_id,
    )

    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    question_items: list[schemas.InterviewQuestionItem] = []
    saved_rows: list[models.InterviewPractice] = []
    for q in ai_res.questions:
        row = models.InterviewPractice(
            user_id=current_user.user_id,
            job_id=job.job_id,
            question=q.question,
            created_at=now_iso,
        )
        db.add(row)
        saved_rows.append(row)
    db.flush()

    for row, q in zip(saved_rows, ai_res.questions):
        question_items.append(
            schemas.InterviewQuestionItem(
                interview_id=row.interview_id,
                question=q.question,
                category=q.category,
                difficulty=q.difficulty,
                expected_points=list(q.expected_answer_points or []),
                skill_tags=list(q.skill_tags or []),
                follow_up_hints=list(q.follow_up_hints or []),
            )
        )
    db.commit()

    return schemas.InterviewQuestionsResponse(
        questions=question_items,
        job_id=job.job_id,
        job_title=ai_res.job_title or job.job_title,
        total_questions=len(question_items),
        categories_covered=list(ai_res.categories_covered or []),
        disclaimer=ai_res.disclaimer,
    )


@app.post("/api/interview/answer", response_model=schemas.InterviewEvaluationResponse)
def evaluate_interview_answer_endpoint(
    payload: schemas.InterviewAnswerRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service),
):
    existing_row: Optional[models.InterviewPractice] = None
    if payload.interview_id is not None:
        existing_row = (
            db.query(models.InterviewPractice)
            .filter(
                models.InterviewPractice.interview_id == payload.interview_id,
                models.InterviewPractice.user_id == current_user.user_id,
            )
            .first()
        )
        if existing_row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview question not found",
            )

    job_title = payload.job_title
    target_job_id = payload.job_id if payload.job_id is not None else (existing_row.job_id if existing_row else None)
    if target_job_id is not None:
        job = get_accessible_job_role(db, target_job_id, current_user.user_id)
        if job is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job role not found",
            )
        if not job_title or job_title == "Target Role":
            job_title = job.job_title

    evaluation = ai_service.evaluate_interview_answer(
        question=payload.question,
        answer=payload.answer,
        job_title=job_title,
        expected_points=payload.expected_points,
        category=payload.category,
    )

    serialized_feedback = serialize_interview_feedback(evaluation)
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if existing_row is not None:
        existing_row.answer = payload.answer
        existing_row.feedback = serialized_feedback
        existing_row.score = evaluation.score
        existing_row.created_at = now_iso
        row = existing_row
    else:
        row = models.InterviewPractice(
            user_id=current_user.user_id,
            job_id=target_job_id,
            question=payload.question,
            answer=payload.answer,
            feedback=serialized_feedback,
            score=evaluation.score,
            created_at=now_iso,
        )
        db.add(row)
    db.commit()
    db.refresh(row)

    record_progress_activity(
        db,
        current_user.user_id,
        "interview_answered",
        f"Completed interview practice ({payload.category})",
        evaluation.score,
    )

    rubric = (
        schemas.InterviewRubricBreakdownItem(**evaluation.rubric_breakdown.model_dump())
        if evaluation.rubric_breakdown is not None
        else None
    )
    assessments = [
        schemas.InterviewConceptAssessmentItem(**item.model_dump())
        for item in (evaluation.concept_assessments or [])
    ]

    return schemas.InterviewEvaluationResponse(
        interview_id=row.interview_id,
        score=evaluation.score,
        feedback=evaluation.feedback,
        strengths=list(evaluation.strengths or []),
        missing_concepts=list(evaluation.missing_concepts or []),
        improvements=list(evaluation.improvement_suggestions or []),
        improvement_suggestions=list(evaluation.improvement_suggestions or []),
        rubric_breakdown=rubric,
        concept_assessments=assessments,
        disclaimer=evaluation.disclaimer,
    )


@app.get("/api/interview/history", response_model=list[schemas.InterviewPracticeResponse])
def get_interview_history(
    job_id: Optional[int] = Query(None),
    answered_only: bool = Query(False),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(models.InterviewPractice).filter(
        models.InterviewPractice.user_id == current_user.user_id
    )
    if job_id is not None:
        query = query.filter(models.InterviewPractice.job_id == job_id)
    if answered_only:
        query = query.filter(
            models.InterviewPractice.answer.isnot(None),
            models.InterviewPractice.score.isnot(None),
        )
    items = query.order_by(
        models.InterviewPractice.created_at.desc(),
        models.InterviewPractice.interview_id.desc(),
    ).all()
    return [interview_model_to_schema(db, item) for item in items]


@app.get("/api/interview/history/{user_id}", response_model=list[schemas.InterviewPracticeResponse])
def get_interview_history_by_user_id(
    user_id: int,
    job_id: Optional[int] = Query(None),
    answered_only: bool = Query(False),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this interview history",
        )
    return get_interview_history(
        job_id=job_id,
        answered_only=answered_only,
        current_user=current_user,
        db=db,
    )


@app.get("/api/interview/{interview_id}", response_model=schemas.InterviewPracticeResponse)
def get_interview_item(
    interview_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = (
        db.query(models.InterviewPractice)
        .filter(
            models.InterviewPractice.interview_id == interview_id,
            models.InterviewPractice.user_id == current_user.user_id,
        )
        .first()
    )
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview practice item not found",
        )
    return interview_model_to_schema(db, item)


# ---------------------------------------------------------------------------
# Student Progress
# ---------------------------------------------------------------------------

@app.get("/api/progress/summary", response_model=schemas.StudentProgressSummaryResponse)
def get_my_progress_summary(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return compute_student_progress_summary(db, current_user.user_id)


@app.get("/api/progress/{user_id}/summary", response_model=schemas.StudentProgressSummaryResponse)
def get_progress_summary_by_user_id(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this progress summary",
        )
    return compute_student_progress_summary(db, user_id)


@app.get("/api/progress", response_model=list[schemas.StudentProgressResponse])
def get_my_progress_feed(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(models.StudentProgress)
        .filter(models.StudentProgress.user_id == current_user.user_id)
        .order_by(
            models.StudentProgress.recorded_at.desc(),
            models.StudentProgress.progress_id.desc(),
        )
        .all()
    )


@app.get("/api/progress/{user_id}", response_model=list[schemas.StudentProgressResponse])
def get_progress_feed_by_user_id(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this progress feed",
        )
    return get_my_progress_feed(current_user=current_user, db=db)


@app.post("/api/progress", response_model=schemas.StudentProgressResponse, status_code=status.HTTP_201_CREATED)
def create_progress_activity(
    payload: schemas.StudentProgressCreate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return record_progress_activity(
        db,
        user_id=current_user.user_id,
        activity_type=payload.activity_type,
        description=payload.description or payload.activity_type,
        progress_value=payload.progress_value,
    )

