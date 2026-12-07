"""Student progress tracking and dynamic SQLite dashboard summary service."""

import datetime
from typing import Optional
from sqlalchemy.orm import Session

from backend.app import models, schemas


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def record_progress_activity(
    db: Session,
    user_id: int,
    activity_type: str,
    description: str,
    progress_value: Optional[float] = None,
) -> models.StudentProgress:
    """Persist a real student progress activity entry to Student_progress."""
    entry = models.StudentProgress(
        user_id=user_id,
        activity_type=activity_type,
        description=description,
        progress_value=progress_value,
        recorded_at=_now_iso(),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def compute_roadmap_completion(db: Session, user_id: int, job_id: Optional[int] = None) -> tuple[int, int, int, int, float]:
    """Return (total, completed, in_progress, pending, completion_percentage) from Learning_roadmaps."""
    query = db.query(models.LearningRoadmap).filter(models.LearningRoadmap.user_id == user_id)
    if job_id is not None:
        query = query.filter(models.LearningRoadmap.job_id == job_id)
    steps = query.all()
    total = len(steps)
    completed = sum(1 for s in steps if s.status == "completed")
    in_progress = sum(1 for s in steps if s.status == "in_progress")
    pending = sum(1 for s in steps if s.status == "pending")
    pct = round((completed / total) * 100.0, 1) if total > 0 else 0.0
    return total, completed, in_progress, pending, pct


def compute_student_progress_summary(db: Session, user_id: int) -> schemas.StudentProgressSummaryResponse:
    """Aggregate student progress metrics directly from SQLite tables (no hardcoded stats)."""
    resumes_count = db.query(models.Resume).filter(models.Resume.user_id == user_id).count()

    analyses = (
        db.query(models.ResumeAnalysis)
        .join(models.Resume, models.Resume.resume_id == models.ResumeAnalysis.resume_id)
        .filter(models.Resume.user_id == user_id)
        .order_by(models.ResumeAnalysis.analyzed_at.desc(), models.ResumeAnalysis.analysis_id.desc())
        .all()
    )
    analyses_count = len(analyses)
    scored_analyses = [a.match_score for a in analyses if a.match_score is not None]
    latest_readiness_score = round(scored_analyses[0], 1) if scored_analyses else None
    average_readiness_score = (
        round(sum(scored_analyses) / len(scored_analyses), 1) if scored_analyses else None
    )

    skills_matched_count = 0
    skills_partial_count = 0
    skills_missing_count = 0
    if analyses:
        latest_analysis_id = analyses[0].analysis_id
        gaps = db.query(models.SkillGap).filter(models.SkillGap.analysis_id == latest_analysis_id).all()
        skills_matched_count = sum(1 for g in gaps if g.status == "matched")
        skills_partial_count = sum(1 for g in gaps if g.status == "partial")
        skills_missing_count = sum(1 for g in gaps if g.status == "missing")

    total_steps, completed_steps, in_progress_steps, pending_steps, completion_pct = compute_roadmap_completion(
        db, user_id
    )

    interviews = (
        db.query(models.InterviewPractice)
        .filter(models.InterviewPractice.user_id == user_id)
        .order_by(models.InterviewPractice.created_at.desc(), models.InterviewPractice.interview_id.desc())
        .all()
    )
    interview_total = len(interviews)
    answered_interviews = [i for i in interviews if i.answer is not None and i.score is not None]
    interview_answered = len(answered_interviews)
    latest_interview_score = round(answered_interviews[0].score, 1) if answered_interviews else None
    average_interview_score = (
        round(sum(i.score for i in answered_interviews) / interview_answered, 1)
        if interview_answered > 0
        else None
    )

    recent_activities = (
        db.query(models.StudentProgress)
        .filter(models.StudentProgress.user_id == user_id)
        .order_by(models.StudentProgress.recorded_at.desc(), models.StudentProgress.progress_id.desc())
        .limit(20)
        .all()
    )

    return schemas.StudentProgressSummaryResponse(
        user_id=user_id,
        resumes_count=resumes_count,
        analyses_count=analyses_count,
        latest_readiness_score=latest_readiness_score,
        average_readiness_score=average_readiness_score,
        skills_matched_count=skills_matched_count,
        skills_partial_count=skills_partial_count,
        skills_missing_count=skills_missing_count,
        roadmap_total_steps=total_steps,
        roadmap_completed_steps=completed_steps,
        roadmap_in_progress_steps=in_progress_steps,
        roadmap_pending_steps=pending_steps,
        roadmap_completion_percentage=completion_pct,
        interview_questions_total=interview_total,
        interview_questions_answered=interview_answered,
        average_interview_score=average_interview_score,
        latest_interview_score=latest_interview_score,
        recent_activities=[
            schemas.StudentProgressResponse.model_validate(item) for item in recent_activities
        ],
    )
