from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from .database import engine, get_db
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
import datetime


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Skillora API",
    version="1.0.0",
    description=(
        "Skillora — AI-Powered Career Readiness, Skill Gap Analysis, Learning Roadmap, "
        "and Interview Preparation Backend API."
    ),
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AIRateLimitError)
async def ai_rate_limit_handler(request: Request, exc: AIRateLimitError):
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={"detail": "AI provider rate limit exceeded. Please try again shortly."},
    )


@app.exception_handler(AITimeoutError)
async def ai_timeout_handler(request: Request, exc: AITimeoutError):
    return JSONResponse(
        status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        content={"detail": "AI provider request timed out. Please try again."},
    )


@app.exception_handler(AINetworkError)
async def ai_network_handler(request: Request, exc: AINetworkError):
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "AI provider is temporarily unreachable. Please try again later."},
    )


@app.exception_handler(AIAuthenticationError)
async def ai_auth_handler(request: Request, exc: AIAuthenticationError):
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "AI service is not configured or provider authentication failed."},
    )


@app.exception_handler(AIMalformedResponseError)
async def ai_malformed_handler(request: Request, exc: AIMalformedResponseError):
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"detail": "AI provider returned an invalid response. Please try again."},
    )


@app.exception_handler(AIProviderError)
async def ai_provider_handler(request: Request, exc: AIProviderError):
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"detail": "AI provider error occurred. Please try again."},
    )


@app.exception_handler(AIError)
async def ai_generic_handler(request: Request, exc: AIError):
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"detail": "AI processing failed. Please try again."},
    )


@app.exception_handler(ResumeExtractionError)
async def resume_extraction_handler(request: Request, exc: ResumeExtractionError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": str(exc)},
    )

@app.get("/api/health", tags=["Health"])
async def health_check():
    return {"status": "ok"}

# 1. User Registration
@app.post("/api/auth/register", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED, tags=["Authentication & Profile"])
def register_user(user_data: schemas.UserCreate, db: Session = Depends(get_db)):
    # Check if email already exists
    existing_user = db.query(models.User).filter(models.User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    hashed_pwd = auth.hash_password(user_data.password)
    new_user = models.User(
        full_name=user_data.full_name,
        email=user_data.email,
        password_hash=hashed_pwd
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # Automatically create an empty student profile linked to this user
    new_profile = models.StudentProfile(user_id=new_user.user_id)
    db.add(new_profile)
    db.commit()

    return new_user

# 2. User Login - Returns JWT Token (supports JSON UserLogin and OAuth2 form-urlencoded for Swagger UI)
@app.post("/api/auth/token", response_model=schemas.Token, tags=["Authentication & Profile"])
async def login_user(request: Request, db: Session = Depends(get_db)):
    content_type = (request.headers.get("content-type") or "").lower()
    email: Optional[str] = None
    password: Optional[str] = None

    if "application/x-www-form-urlencoded" in content_type or "multipart/form-data" in content_type:
        form = await request.form()
        email = form.get("username") or form.get("email")
        password = form.get("password")
    else:
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid login payload")
        login_data = schemas.UserLogin(**body)
        email = login_data.email
        password = login_data.password

    if not email or not password:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Email and password are required",
        )

    user = db.query(models.User).filter(models.User.email == email).first()
    if not user or not auth.verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    access_token = auth.create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}


# 2b. JSON Login convenience endpoint
@app.post("/api/auth/login", response_model=schemas.Token, tags=["Authentication & Profile"])
def login_user_json(user_data: schemas.UserLogin, db: Session = Depends(get_db)):
    """Authenticate with email and password and return a JWT bearer token."""
    user = db.query(models.User).filter(models.User.email == user_data.email).first()
    if not user or not auth.verify_password(user_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    access_token = auth.create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}


# 2c. Current Authenticated User
@app.get("/api/auth/me", response_model=schemas.UserResponse, tags=["Authentication & Profile"])
def get_me(current_user: models.User = Depends(get_current_user)):
    """Return the authenticated user's account details."""
    return current_user


# 2d. Logout acknowledgement (stateless JWT client discard)
@app.post("/api/auth/logout", response_model=schemas.LogoutResponse, tags=["Authentication & Profile"])
def logout_user(current_user: models.User = Depends(get_current_user)):
    """Acknowledge logout for the authenticated user (client discards JWT)."""
    return schemas.LogoutResponse(message="Logged out successfully")


# 3a. Get Current User's Profile
@app.get("/api/profile", response_model=schemas.StudentProfileResponse, tags=["Authentication & Profile"])
def get_my_profile(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(models.StudentProfile).filter(models.StudentProfile.user_id == current_user.user_id).first()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found for this user")
    return profile


# 3b. Update Current User's Profile
@app.put("/api/profile", response_model=schemas.StudentProfileResponse, tags=["Authentication & Profile"])
def update_my_profile(
    profile_update: schemas.StudentProfileUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(models.StudentProfile).filter(models.StudentProfile.user_id == current_user.user_id).first()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found for this user")
    for key, value in profile_update.model_dump(exclude_unset=True).items():
        setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return profile

# 3. Get Student Profile by user_id
@app.get("/api/profile/{user_id}", response_model=schemas.StudentProfileResponse, tags=["Authentication & Profile"])
def get_profile(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot access another user's profile")
    profile = db.query(models.StudentProfile).filter(models.StudentProfile.user_id == user_id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found for this user"
        )
    return profile

# 4. Update Student Profile by user_id
@app.put("/api/profile/{user_id}", response_model=schemas.StudentProfileResponse, tags=["Authentication & Profile"])
def update_profile(
    user_id: int,
    profile_update: schemas.StudentProfileUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot update another user's profile")
    profile = db.query(models.StudentProfile).filter(models.StudentProfile.user_id == user_id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found for this user"
        )

    for key, value in profile_update.model_dump(exclude_unset=True).items():
        setattr(profile, key, value)

    db.commit()
    db.refresh(profile)
    return profile

# 5. Upload Resume
@app.post("/api/resumes/upload", response_model=schemas.ResumeResponse, status_code=status.HTTP_201_CREATED, tags=["Resumes"])
def upload_resume(
    file: UploadFile = File(...),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Save file securely
    original_filename, file_path, file_type = save_upload_file(file)

    # Create resume record
    new_resume = models.Resume(
        user_id=current_user.user_id,
        file_name=original_filename,
        file_path=file_path,
        file_type=file_type
    )
    db.add(new_resume)
    db.commit()
    db.refresh(new_resume)

    record_progress_activity(
        db=db,
        user_id=current_user.user_id,
        activity_type="resume_uploaded",
        description=f"Uploaded resume '{original_filename}'",
        progress_value=None,
    )

    return new_resume

# 6. List User's Resumes
@app.get("/api/resumes", response_model=list[schemas.ResumeResponse], tags=["Resumes"])
def list_resumes(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    resumes = db.query(models.Resume).filter(models.Resume.user_id == current_user.user_id).all()
    return resumes

# 7. Get Single Resume (ownership verified)
@app.get("/api/resumes/{resume_id}", response_model=schemas.ResumeResponse, tags=["Resumes"])
def get_resume(
    resume_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    resume = db.query(models.Resume).filter(
        models.Resume.resume_id == resume_id,
        models.Resume.user_id == current_user.user_id
    ).first()
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found"
        )
    return resume

# 7b. Extract Text from Resume (ownership verified)
@app.get("/api/resumes/{resume_id}/text", response_model=schemas.ResumeTextResponse, tags=["Resumes"])
def get_resume_text(
    resume_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    resume = db.query(models.Resume).filter(
        models.Resume.resume_id == resume_id,
        models.Resume.user_id == current_user.user_id
    ).first()
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found"
        )
    try:
        text = read_and_extract_resume_text(resume.file_path, resume.file_type)
    except ResumeExtractionError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    return schemas.ResumeTextResponse(
        resume_id=resume.resume_id,
        file_name=resume.file_name,
        file_type=resume.file_type,
        extracted_text=text,
        character_count=len(text),
    )


# 8. Delete Resume (ownership verified + file cleanup)
@app.delete("/api/resumes/{resume_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Resumes"])
def delete_resume(
    resume_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    resume = db.query(models.Resume).filter(
        models.Resume.resume_id == resume_id,
        models.Resume.user_id == current_user.user_id
    ).first()
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found"
        )

    # Delete physical file
    delete_file(resume.file_path)

    # Delete database record
    db.delete(resume)
    db.commit()

    return None


# =====================================================================
# AI-Powered Analysis Endpoints
# =====================================================================

# 9. Analyze Resume - Extract structured information
@app.post("/api/analysis/resume/{resume_id}", response_model=schemas.ResumeExtractionApiResponse, tags=["AI Analysis & Skill Gaps"])
def analyze_resume(
    resume_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service)
):
    """Extract structured information from a resume using AI."""
    resume = db.query(models.Resume).filter(
        models.Resume.resume_id == resume_id,
        models.Resume.user_id == current_user.user_id
    ).first()
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    try:
        extraction = ai_service.analyze_resume(resume_id, current_user.user_id)
        data = extraction.model_dump()
        return schemas.ResumeExtractionApiResponse(
            resume_id=resume.resume_id,
            file_name=resume.file_name,
            **data,
        )
    except ResumeExtractionError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# 10. Analyze Job Description - Extract structured requirements
@app.post("/api/analysis/job/{job_id}", response_model=schemas.JobDescriptionAnalysisApiResponse, tags=["AI Analysis & Skill Gaps"])
def analyze_job(
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service)
):
    """Analyze a job description and extract structured requirements using AI."""
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job role not found")

    try:
        job_analysis = ai_service.analyze_job_description(job_id, current_user.user_id)
        data = job_analysis.model_dump()
        # Populate required_skills on user-owned job if currently blank
        if job.user_id == current_user.user_id and not job.required_skills:
            extracted_names = [
                item.skill_name for item in job_analysis.required_technical_skills if item.skill_name
            ] + [
                item.skill_name for item in job_analysis.tools_technologies if item.skill_name
            ]
            if not extracted_names and job_analysis.extracted_required_skills:
                extracted_names = list(job_analysis.extracted_required_skills)
            if extracted_names:
                job.required_skills = ", ".join(dict.fromkeys(extracted_names))
                db.commit()
        return schemas.JobDescriptionAnalysisApiResponse(
            job_id=job.job_id,
            job_title=job_analysis.job_title or job.job_title,
            company_summary=job_analysis.company_summary,
            extracted_required_skills=job_analysis.extracted_required_skills,
            experience_level=job_analysis.experience_level,
            key_responsibilities=job_analysis.key_responsibilities,
            required_technical_skills=data["required_technical_skills"],
            preferred_technical_skills=data["preferred_technical_skills"],
            soft_skills=data["soft_skills"],
            education_requirements=data["education_requirements"],
            experience_requirements=data["experience_requirements"],
            responsibilities=data["responsibilities"],
            tools_technologies=data["tools_technologies"],
            important_qualifications=data["important_qualifications"],
            missing_information=job_analysis.missing_information,
            analysis_notes=job_analysis.analysis_notes,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# 11. Match Resume to Job - Skill gap analysis
@app.post("/api/analysis/match/{resume_id}/{job_id}", response_model=schemas.ResumeAnalysisResponse, tags=["AI Analysis & Skill Gaps"])
def match_resume_to_job(
    resume_id: int,
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service)
):
    """Match a resume against a job description and identify skill gaps."""
    resume = db.query(models.Resume).filter(
        models.Resume.resume_id == resume_id,
        models.Resume.user_id == current_user.user_id
    ).first()
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if not resume or not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume or job not found")

    try:
        skill_match = ai_service.match_resume_to_job(resume_id, job_id, current_user.user_id)
    except ResumeExtractionError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

    analysis, gap_items = upsert_resume_analysis(
        db=db,
        resume_id=resume_id,
        job_id=job_id,
        match_score=skill_match.match_score,
        strengths=skill_match.strengths,
        weaknesses=skill_match.weaknesses,
        suggestions=skill_match.recommendations,
        skill_evaluations=skill_match.skill_evaluations,
    )

    record_progress_activity(
        db=db,
        user_id=current_user.user_id,
        activity_type="skill_match_completed",
        description=f"Matched '{resume.file_name}' against '{job.job_title}'",
        progress_value=skill_match.match_score,
    )

    return schemas.ResumeAnalysisResponse(
        analysis_id=analysis.analysis_id,
        resume_id=resume_id,
        job_id=job_id,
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


# 12. Career Readiness Score (full pipeline: extract + analyze + match + readiness)
@app.post("/api/analysis/readiness/{resume_id}/{job_id}", response_model=schemas.ResumeAnalysisResponse, tags=["AI Analysis & Skill Gaps"])
def calculate_readiness(
    resume_id: int,
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service)
):
    """Calculate career readiness score for a resume against a job."""
    resume = db.query(models.Resume).filter(
        models.Resume.resume_id == resume_id,
        models.Resume.user_id == current_user.user_id
    ).first()
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if not resume or not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume or job not found")

    try:
        if hasattr(ai_service, "run_full_analysis"):
            bundle = ai_service.run_full_analysis(resume_id, job_id, current_user.user_id)
            career_score = bundle["career_score"]
            skill_match = bundle["skill_match"]
        else:
            career_score = ai_service.calculate_career_readiness(resume_id, job_id, current_user.user_id)
            skill_match = None
    except ResumeExtractionError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

    analysis, skill_gap_items = upsert_resume_analysis(
        db=db,
        resume_id=resume_id,
        job_id=job_id,
        match_score=career_score.overall_score,
        strengths=career_score.strengths,
        weaknesses=career_score.weaknesses,
        suggestions=career_score.improvement_suggestions,
        skill_evaluations=skill_match.skill_evaluations if skill_match is not None else None,
    )

    record_progress_activity(
        db=db,
        user_id=current_user.user_id,
        activity_type="readiness_scored",
        description=f"Career readiness score for '{job.job_title}'",
        progress_value=career_score.overall_score,
    )

    return schemas.ResumeAnalysisResponse(
        analysis_id=analysis.analysis_id,
        resume_id=resume_id,
        job_id=job_id,
        resume_file_name=resume.file_name,
        job_title=job.job_title,
        match_score=analysis.match_score,
        skill_match_score=skill_match.match_score if skill_match else None,
        technical_skill_score=career_score.technical_skill_score,
        qualification_score=career_score.qualification_score,
        experience_score=career_score.experience_score,
        components=[
            schemas.ScoreComponentItem(
                name=c.name,
                score=c.score,
                weight=c.weight,
                explanation=c.explanation,
                details=c.details,
            )
            for c in career_score.components
        ],
        strengths=analysis.strengths,
        weaknesses=analysis.weaknesses,
        suggestions=analysis.suggestions,
        skill_gaps=skill_gap_items,
        analyzed_at=analysis.analyzed_at,
        disclaimer=career_score.disclaimer,
        evaluation_method=career_score.evaluation_method,
    )


# 12b. Get User's Analysis History
@app.get("/api/analysis/history", response_model=list[schemas.ResumeAnalysisResponse], tags=["AI Analysis & Skill Gaps"])
def get_analysis_history(
    resume_id: Optional[int] = Query(default=None),
    job_id: Optional[int] = Query(default=None),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve all persisted resume analyses for the authenticated user."""
    query = (
        db.query(models.ResumeAnalysis)
        .join(models.Resume, models.Resume.resume_id == models.ResumeAnalysis.resume_id)
        .filter(models.Resume.user_id == current_user.user_id)
    )
    if resume_id is not None:
        query = query.filter(models.ResumeAnalysis.resume_id == resume_id)
    if job_id is not None:
        query = query.filter(models.ResumeAnalysis.job_id == job_id)

    analyses = query.order_by(models.ResumeAnalysis.analyzed_at.desc(), models.ResumeAnalysis.analysis_id.desc()).all()
    return [build_analysis_response(db, a) for a in analyses]


# 12c. Get Single Analysis Result
@app.get("/api/analysis/{analysis_id}", response_model=schemas.ResumeAnalysisResponse, tags=["AI Analysis & Skill Gaps"])
def get_analysis_detail(
    analysis_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve a specific persisted resume analysis (ownership verified)."""
    analysis = (
        db.query(models.ResumeAnalysis)
        .join(models.Resume, models.Resume.resume_id == models.ResumeAnalysis.resume_id)
        .filter(
            models.ResumeAnalysis.analysis_id == analysis_id,
            models.Resume.user_id == current_user.user_id,
        )
        .first()
    )
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    return build_analysis_response(db, analysis)


# 12d. Get Skill Gaps for an Analysis
@app.get("/api/analysis/{analysis_id}/skill-gaps", response_model=list[schemas.SkillGapItem], tags=["AI Analysis & Skill Gaps"])
def get_analysis_skill_gaps(
    analysis_id: int,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve persisted skill gaps for an analysis (ownership verified)."""
    analysis = (
        db.query(models.ResumeAnalysis)
        .join(models.Resume, models.Resume.resume_id == models.ResumeAnalysis.resume_id)
        .filter(
            models.ResumeAnalysis.analysis_id == analysis_id,
            models.Resume.user_id == current_user.user_id,
        )
        .first()
    )
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")

    query = db.query(models.SkillGap).filter(models.SkillGap.analysis_id == analysis_id)
    if status_filter:
        if status_filter not in {"matched", "missing", "partial"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid skill gap status filter")
        query = query.filter(models.SkillGap.status == status_filter)
    gaps = query.order_by(models.SkillGap.gap_id.asc()).all()
    return [
        schemas.SkillGapItem(
            gap_id=g.gap_id,
            skill_name=g.skill_name,
            status=g.status,
            priority=g.priority,
        )
        for g in gaps
    ]


# 12e. Get Skill Gaps (latest analysis or filtered by analysis_id / job_id / status)
@app.get("/api/skill-gaps", response_model=list[schemas.SkillGapItem], tags=["AI Analysis & Skill Gaps"])
def list_skill_gaps(
    analysis_id: Optional[int] = Query(default=None),
    job_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve skill gaps for the authenticated user's latest or specified analysis."""
    if status_filter and status_filter not in {"matched", "missing", "partial"}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid skill gap status filter")

    analysis_query = (
        db.query(models.ResumeAnalysis)
        .join(models.Resume, models.Resume.resume_id == models.ResumeAnalysis.resume_id)
        .filter(models.Resume.user_id == current_user.user_id)
    )
    if analysis_id is not None:
        analysis_query = analysis_query.filter(models.ResumeAnalysis.analysis_id == analysis_id)
    if job_id is not None:
        analysis_query = analysis_query.filter(models.ResumeAnalysis.job_id == job_id)

    analysis = analysis_query.order_by(
        models.ResumeAnalysis.analyzed_at.desc(),
        models.ResumeAnalysis.analysis_id.desc(),
    ).first()

    if not analysis:
        return []

    gap_query = db.query(models.SkillGap).filter(models.SkillGap.analysis_id == analysis.analysis_id)
    if status_filter:
        gap_query = gap_query.filter(models.SkillGap.status == status_filter)
    gaps = gap_query.order_by(models.SkillGap.gap_id.asc()).all()
    return [
        schemas.SkillGapItem(
            gap_id=g.gap_id,
            skill_name=g.skill_name,
            status=g.status,
            priority=g.priority,
        )
        for g in gaps
    ]


# =====================================================================
# Learning Roadmap Endpoints
# =====================================================================

# 13. Generate Learning Roadmap (replaces previous steps for user+job to prevent duplicates)
@app.post("/api/roadmap/generate/{resume_id}/{job_id}", response_model=list[schemas.RoadmapStepResponse], tags=["Learning Roadmap"])
def generate_roadmap(
    resume_id: int,
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service)
):
    """Generate a personalized learning roadmap based on skill gaps."""
    resume = db.query(models.Resume).filter(
        models.Resume.resume_id == resume_id,
        models.Resume.user_id == current_user.user_id
    ).first()
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if not resume or not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume or job not found")

    try:
        roadmap = ai_service.generate_learning_roadmap(resume_id, job_id, current_user.user_id)
    except ResumeExtractionError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

    saved_steps = replace_learning_roadmap(
        db=db,
        user_id=current_user.user_id,
        job_id=job_id,
        roadmap_steps=roadmap.roadmap_steps,
    )
    record_progress_activity(
        db=db,
        user_id=current_user.user_id,
        activity_type="roadmap_generated",
        description=f"Generated {len(saved_steps)} learning steps for '{job.job_title}'",
        progress_value=0.0,
    )
    return [roadmap_model_to_schema(step) for step in saved_steps]


# 14. Get Current User's Learning Roadmap
@app.get("/api/roadmap", response_model=list[schemas.RoadmapStepResponse], tags=["Learning Roadmap"])
def get_my_roadmap(
    job_id: Optional[int] = Query(default=None),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all roadmap steps for the authenticated user."""
    query = db.query(models.LearningRoadmap).filter(
        models.LearningRoadmap.user_id == current_user.user_id
    )
    if job_id is not None:
        query = query.filter(models.LearningRoadmap.job_id == job_id)
    steps = query.order_by(models.LearningRoadmap.step_order.asc(), models.LearningRoadmap.roadmap_id.asc()).all()
    return [roadmap_model_to_schema(step) for step in steps]


# 14b. Get User's Learning Roadmap (by user_id, ownership verified)
@app.get("/api/roadmap/{user_id}", response_model=list[schemas.RoadmapStepResponse], tags=["Learning Roadmap"])
def get_roadmap(
    user_id: int,
    job_id: Optional[int] = Query(default=None),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all roadmap steps for a user."""
    if current_user.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this roadmap")

    query = db.query(models.LearningRoadmap).filter(
        models.LearningRoadmap.user_id == user_id
    )
    if job_id is not None:
        query = query.filter(models.LearningRoadmap.job_id == job_id)
    roadmap_steps = query.order_by(models.LearningRoadmap.step_order.asc(), models.LearningRoadmap.roadmap_id.asc()).all()
    return [roadmap_model_to_schema(step) for step in roadmap_steps]


# 15. Update Roadmap Step Status
@app.put("/api/roadmap/step/{roadmap_id}", response_model=schemas.RoadmapStepResponse, tags=["Learning Roadmap"])
def update_roadmap_step(
    roadmap_id: int,
    status_update: schemas.StudentProgressUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update the status of a roadmap step."""
    step = db.query(models.LearningRoadmap).filter(
        models.LearningRoadmap.roadmap_id == roadmap_id,
        models.LearningRoadmap.user_id == current_user.user_id
    ).first()

    if not step:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap step not found")

    if status_update.status not in {"pending", "in_progress", "completed"}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid roadmap status")

    step.status = status_update.status
    db.commit()
    db.refresh(step)

    _, _, _, _, completion_pct = compute_roadmap_completion(db, current_user.user_id)
    record_progress_activity(
        db=db,
        user_id=current_user.user_id,
        activity_type="roadmap_step_updated",
        description=f"Updated '{step.skill_name}' step {step.step_order} to '{step.status}'",
        progress_value=completion_pct,
    )
    return roadmap_model_to_schema(step)


# =====================================================================
# Interview Practice Endpoints
# =====================================================================

# 16. Generate Interview Questions
@app.post("/api/interview/questions", response_model=schemas.InterviewQuestionsResponse, tags=["Interview Practice"])
def generate_interview_questions(
    request: schemas.InterviewQuestionRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service)
):
    """Generate interview questions for a job role and save them for practice."""
    job = get_accessible_job_role(db, request.job_id, current_user.user_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job role not found")

    if request.resume_id is not None:
        resume = db.query(models.Resume).filter(
            models.Resume.resume_id == request.resume_id,
            models.Resume.user_id == current_user.user_id,
        ).first()
        if not resume:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")

    try:
        questions_response = ai_service.generate_interview_questions(
            job_id=request.job_id,
            user_id=current_user.user_id,
            num_questions=request.num_questions,
            categories=request.categories,
            difficulty_mix=request.difficulty_mix,
            resume_id=request.resume_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    saved_items: list[tuple[models.InterviewPractice, object]] = []
    for q in questions_response.questions:
        # Reuse an identical unanswered question for the same user & job if present
        existing_unanswered = (
            db.query(models.InterviewPractice)
            .filter(
                models.InterviewPractice.user_id == current_user.user_id,
                models.InterviewPractice.job_id == request.job_id,
                models.InterviewPractice.question == q.question,
                models.InterviewPractice.answer.is_(None),
            )
            .first()
        )
        if existing_unanswered:
            interview = existing_unanswered
        else:
            interview = models.InterviewPractice(
                user_id=current_user.user_id,
                job_id=request.job_id,
                question=q.question,
                created_at=now_iso,
            )
            db.add(interview)
        saved_items.append((interview, q))

    db.commit()
    for interview, _ in saved_items:
        db.refresh(interview)

    return schemas.InterviewQuestionsResponse(
        questions=[
            schemas.InterviewQuestionItem(
                interview_id=interview.interview_id,
                question=interview.question,
                category=q.category,
                difficulty=q.difficulty,
                expected_points=list(getattr(q, "expected_answer_points", []) or []),
                skill_tags=list(getattr(q, "skill_tags", []) or []),
                follow_up_hints=list(getattr(q, "follow_up_hints", []) or []),
            )
            for interview, q in saved_items
        ],
        job_id=job.job_id,
        job_title=questions_response.job_title or job.job_title,
        total_questions=len(saved_items),
        categories_covered=questions_response.categories_covered,
        disclaimer=questions_response.disclaimer,
    )


# 17. Submit Interview Answer
@app.post("/api/interview/answer", response_model=schemas.InterviewEvaluationResponse, tags=["Interview Practice"])
def submit_interview_answer(
    request: schemas.InterviewAnswerRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_service: AIIntegrationService = Depends(get_ai_service)
):
    """Submit and evaluate an interview answer using AI and save feedback and score."""
    interview = None
    if request.interview_id is not None:
        interview = db.query(models.InterviewPractice).filter(
            models.InterviewPractice.interview_id == request.interview_id,
            models.InterviewPractice.user_id == current_user.user_id,
        ).first()
        if not interview:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview question not found")

    if request.job_id is not None:
        job = get_accessible_job_role(db, request.job_id, current_user.user_id)
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job role not found")
        resolved_job_title = job.job_title
    elif interview and interview.job_id is not None:
        linked_job = db.query(models.JobRole).filter(models.JobRole.job_id == interview.job_id).first()
        resolved_job_title = linked_job.job_title if linked_job else request.job_title
    else:
        resolved_job_title = request.job_title

    evaluation = ai_service.evaluate_interview_answer(
        question=request.question,
        answer=request.answer,
        job_title=resolved_job_title,
        expected_points=request.expected_points,
        category=request.category,
    )

    if interview is None:
        query = db.query(models.InterviewPractice).filter(
            models.InterviewPractice.user_id == current_user.user_id,
            models.InterviewPractice.question == request.question,
        )
        if request.job_id is not None:
            query = query.filter(models.InterviewPractice.job_id == request.job_id)
        interview = query.order_by(models.InterviewPractice.interview_id.desc()).first()

    if interview is None:
        interview = models.InterviewPractice(
            user_id=current_user.user_id,
            job_id=request.job_id,
            question=request.question,
        )
        db.add(interview)

    interview.answer = request.answer
    interview.feedback = serialize_interview_feedback(evaluation)
    interview.score = evaluation.score
    interview.created_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    db.commit()
    db.refresh(interview)

    record_progress_activity(
        db=db,
        user_id=current_user.user_id,
        activity_type="interview_completed",
        description=f"Completed interview practice for '{resolved_job_title}'",
        progress_value=evaluation.score,
    )

    suggestions = list(getattr(evaluation, "improvement_suggestions", []) or [])
    raw_rubric = getattr(evaluation, "rubric_breakdown", None)
    rubric_payload = raw_rubric.model_dump() if hasattr(raw_rubric, "model_dump") else raw_rubric
    assessments_payload = [
        item.model_dump() if hasattr(item, "model_dump") else item
        for item in (getattr(evaluation, "concept_assessments", []) or [])
    ]
    return schemas.InterviewEvaluationResponse(
        interview_id=interview.interview_id,
        score=evaluation.score,
        feedback=evaluation.feedback,
        strengths=list(getattr(evaluation, "strengths", []) or []),
        missing_concepts=list(getattr(evaluation, "missing_concepts", []) or []),
        improvements=suggestions,
        improvement_suggestions=suggestions,
        rubric_breakdown=rubric_payload,
        concept_assessments=assessments_payload,
        disclaimer=getattr(evaluation, "disclaimer", None),
    )


# 18. Get Current User's Interview History
@app.get("/api/interview/history", response_model=list[schemas.InterviewPracticeResponse], tags=["Interview Practice"])
def get_my_interview_history(
    job_id: Optional[int] = Query(default=None),
    answered_only: bool = Query(default=False),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get interview practice history for the authenticated user."""
    query = db.query(models.InterviewPractice).filter(
        models.InterviewPractice.user_id == current_user.user_id
    )
    if job_id is not None:
        query = query.filter(models.InterviewPractice.job_id == job_id)
    if answered_only:
        query = query.filter(models.InterviewPractice.answer.isnot(None))
    interviews = query.order_by(
        models.InterviewPractice.created_at.desc(),
        models.InterviewPractice.interview_id.desc(),
    ).all()
    return [interview_model_to_schema(db, i) for i in interviews]


# 18b. Get Interview History by user_id
@app.get("/api/interview/history/{user_id}", response_model=list[schemas.InterviewPracticeResponse], tags=["Interview Practice"])
def get_interview_history(
    user_id: int,
    job_id: Optional[int] = Query(default=None),
    answered_only: bool = Query(default=False),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get interview practice history for a user (ownership verified)."""
    if current_user.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this history")

    query = db.query(models.InterviewPractice).filter(
        models.InterviewPractice.user_id == user_id
    )
    if job_id is not None:
        query = query.filter(models.InterviewPractice.job_id == job_id)
    if answered_only:
        query = query.filter(models.InterviewPractice.answer.isnot(None))
    interviews = query.order_by(
        models.InterviewPractice.created_at.desc(),
        models.InterviewPractice.interview_id.desc(),
    ).all()
    return [interview_model_to_schema(db, i) for i in interviews]


# 18c. Get Single Interview Practice Session Item
@app.get("/api/interview/{interview_id}", response_model=schemas.InterviewPracticeResponse, tags=["Interview Practice"])
def get_interview_detail(
    interview_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve a single interview practice record (ownership verified)."""
    interview = db.query(models.InterviewPractice).filter(
        models.InterviewPractice.interview_id == interview_id,
        models.InterviewPractice.user_id == current_user.user_id,
    ).first()
    if not interview:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found")
    return interview_model_to_schema(db, interview)


# =====================================================================
# Job Role Endpoints
# =====================================================================

# 19. Create Job Role (reuses identical user-created job role if present)
@app.post("/api/jobs", response_model=schemas.JobRoleResponse, status_code=status.HTTP_201_CREATED, tags=["Job Roles"])
def create_job_role(
    job_data: schemas.JobRoleCreate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new custom job role or reuse an identical existing one."""
    job, _ = create_or_reuse_job_role(db, current_user.user_id, job_data)
    return job


# 20. List Available Job Roles (catalog + user's custom roles)
@app.get("/api/jobs", response_model=list[schemas.JobRoleResponse], tags=["Job Roles"])
def list_job_roles(
    q: Optional[str] = Query(default=None, description="Optional search query for job title, company, or skills"),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List available catalog job roles and the authenticated student's custom job roles."""
    return list_available_job_roles(db, current_user.user_id, search=q)


# 21. Get Job Role (accessible catalog or user-owned role)
@app.get("/api/jobs/{job_id}", response_model=schemas.JobRoleResponse, tags=["Job Roles"])
def get_job_role(
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get a specific job role's description and required skills."""
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job role not found")
    return job


# 21b. Update User-Owned Job Role
@app.put("/api/jobs/{job_id}", response_model=schemas.JobRoleResponse, tags=["Job Roles"])
def update_job_role(
    job_id: int,
    job_update: schemas.JobRoleUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update a user-owned custom job role."""
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job role not found")
    if job.user_id is None or job.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify a shared catalog job role")

    for key, value in job_update.model_dump(exclude_unset=True).items():
        setattr(job, key, value)
    db.commit()
    db.refresh(job)
    return job


# 22. Delete User-Owned Job Role
@app.delete("/api/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Job Roles"])
def delete_job_role(
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a user-owned custom job role."""
    job = get_accessible_job_role(db, job_id, current_user.user_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job role not found")
    if job.user_id is None or job.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot delete a shared catalog job role")

    db.delete(job)
    db.commit()
    return None


# =====================================================================
# Student Progress Endpoints
# =====================================================================

# 23a. Get Current User's Aggregated Progress Summary (from real SQLite data)
@app.get("/api/progress/summary", response_model=schemas.StudentProgressSummaryResponse, tags=["Student Progress"])
def get_my_progress_summary(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get aggregated student progress metrics computed from SQLite."""
    return compute_student_progress_summary(db, current_user.user_id)


# 23b. Get Current User's Progress Activity Feed
@app.get("/api/progress", response_model=list[schemas.StudentProgressResponse], tags=["Student Progress"])
def get_my_progress(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get progress activity records for the authenticated user."""
    return (
        db.query(models.StudentProgress)
        .filter(models.StudentProgress.user_id == current_user.user_id)
        .order_by(models.StudentProgress.recorded_at.desc(), models.StudentProgress.progress_id.desc())
        .all()
    )


# 23c. Record a Learning Progress Activity
@app.post("/api/progress", response_model=schemas.StudentProgressResponse, status_code=status.HTTP_201_CREATED, tags=["Student Progress"])
def log_student_progress(
    payload: schemas.StudentProgressCreate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Record a learning progress milestone for the authenticated user."""
    return record_progress_activity(
        db=db,
        user_id=current_user.user_id,
        activity_type=payload.activity_type,
        description=payload.description or payload.activity_type,
        progress_value=payload.progress_value,
    )


# 23d. Get Student Progress Summary by user_id (ownership verified)
@app.get("/api/progress/{user_id}/summary", response_model=schemas.StudentProgressSummaryResponse, tags=["Student Progress"])
def get_student_progress_summary(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get aggregated student progress summary for a user."""
    if current_user.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this progress")
    return compute_student_progress_summary(db, user_id)


# 23e. Get Student Progress Activity by user_id (ownership verified)
@app.get("/api/progress/{user_id}", response_model=list[schemas.StudentProgressResponse], tags=["Student Progress"])
def get_student_progress(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get progress activity records for a user."""
    if current_user.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this progress")

    return db.query(models.StudentProgress).filter(
        models.StudentProgress.user_id == user_id
    ).order_by(models.StudentProgress.recorded_at.desc(), models.StudentProgress.progress_id.desc()).all()