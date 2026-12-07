"""Database persistence helpers for Skillora analyses, skill gaps, and roadmaps."""

import datetime
import json
from typing import Any, Optional
from sqlalchemy.orm import Session

from backend.app import models, schemas


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def serialize_roadmap_resource(step: Any) -> Optional[str]:
    """Serialize AI RoadmapStep metadata cleanly into Learning_roadmaps.resource."""
    resources_payload = []
    for res in getattr(step, "resources", []) or []:
        if isinstance(res, dict):
            resources_payload.append(res)
        elif hasattr(res, "model_dump"):
            resources_payload.append(res.model_dump())
    payload = {
        "learning_objective": getattr(step, "learning_objective", None),
        "estimated_duration_hours": getattr(step, "estimated_duration_hours", None),
        "resources": resources_payload,
        "prerequisites": list(getattr(step, "prerequisites", []) or []),
    }
    return json.dumps(payload)


def parse_roadmap_resource(raw_resource: Optional[str]) -> dict[str, Any]:
    """Parse Learning_roadmaps.resource whether stored as JSON metadata or a plain URL string."""
    if not raw_resource:
        return {
            "primary_url": None,
            "learning_objective": None,
            "estimated_duration_hours": None,
            "resources": [],
            "prerequisites": [],
        }
    stripped = raw_resource.strip()
    if stripped.startswith("{"):
        try:
            data = json.loads(stripped)
            if isinstance(data, dict):
                resources = data.get("resources") or []
                primary_url = None
                for res in resources:
                    if isinstance(res, dict) and res.get("url"):
                        primary_url = res["url"]
                        break
                return {
                    "primary_url": primary_url or raw_resource,
                    "learning_objective": data.get("learning_objective"),
                    "estimated_duration_hours": data.get("estimated_duration_hours"),
                    "resources": resources,
                    "prerequisites": data.get("prerequisites") or [],
                }
        except json.JSONDecodeError:
            pass
    return {
        "primary_url": raw_resource,
        "learning_objective": None,
        "estimated_duration_hours": None,
        "resources": [{"title": "Learning Resource", "url": raw_resource, "resource_type": "other", "is_free": True}],
        "prerequisites": [],
    }


def roadmap_model_to_schema(step: models.LearningRoadmap) -> schemas.RoadmapStepResponse:
    parsed = parse_roadmap_resource(step.resource)
    return schemas.RoadmapStepResponse(
        roadmap_id=step.roadmap_id,
        user_id=step.user_id,
        job_id=step.job_id,
        skill_name=step.skill_name,
        resource=parsed["primary_url"],
        learning_objective=parsed["learning_objective"],
        estimated_duration_hours=parsed["estimated_duration_hours"],
        resources=parsed["resources"],
        prerequisites=parsed["prerequisites"],
        step_order=step.step_order,
        status=step.status or "pending",
        created_at=step.created_at,
    )


def upsert_resume_analysis(
    db: Session,
    resume_id: int,
    job_id: int,
    match_score: Optional[float],
    strengths: Optional[list[str]],
    weaknesses: Optional[list[str]],
    suggestions: Optional[list[str]],
    skill_evaluations: Optional[list[Any]] = None,
) -> tuple[models.ResumeAnalysis, list[schemas.SkillGapItem]]:
    """Create or update a canonical ResumeAnalysis record for (resume_id, job_id) and sync SkillGaps."""
    existing_records = (
        db.query(models.ResumeAnalysis)
        .filter(
            models.ResumeAnalysis.resume_id == resume_id,
            models.ResumeAnalysis.job_id == job_id,
        )
        .order_by(models.ResumeAnalysis.analysis_id.desc())
        .all()
    )

    if existing_records:
        analysis = existing_records[0]
        # Clean up any legacy duplicate rows for the same (resume_id, job_id)
        for duplicate in existing_records[1:]:
            db.delete(duplicate)
    else:
        analysis = models.ResumeAnalysis(resume_id=resume_id, job_id=job_id)
        db.add(analysis)

    analysis.match_score = match_score
    analysis.strengths = "\n".join(strengths) if strengths else None
    analysis.weaknesses = "\n".join(weaknesses) if weaknesses else None
    analysis.suggestions = "\n".join(suggestions) if suggestions else None
    analysis.analyzed_at = _now_iso()
    db.flush()

    gap_items: list[schemas.SkillGapItem] = []
    if skill_evaluations is not None:
        db.query(models.SkillGap).filter(models.SkillGap.analysis_id == analysis.analysis_id).delete()
        seen_skills: set[str] = set()
        saved_pairs: list[tuple[models.SkillGap, Any]] = []
        for gap in skill_evaluations:
            raw_name = (getattr(gap, "skill_name", "") or "").strip()
            if not raw_name:
                continue
            key = raw_name.lower()
            if key in seen_skills:
                continue
            seen_skills.add(key)

            status_val = getattr(gap, "status", "missing")
            if status_val not in ("matched", "missing", "partial"):
                status_val = "missing"
            priority_val = getattr(gap, "priority", None)
            if priority_val not in ("high", "medium", "low", None):
                priority_val = None

            sg = models.SkillGap(
                analysis_id=analysis.analysis_id,
                skill_name=raw_name,
                status=status_val,
                priority=priority_val,
            )
            db.add(sg)
            saved_pairs.append((sg, gap))

        db.flush()
        gap_items = [
            schemas.SkillGapItem(
                gap_id=sg.gap_id,
                skill_name=sg.skill_name,
                status=sg.status,
                priority=sg.priority,
                evidence=getattr(gap, "evidence", None),
                explanation=getattr(gap, "explanation", None),
                is_required=getattr(gap, "is_required", None),
                category=getattr(gap, "category", None),
            )
            for sg, gap in saved_pairs
        ]
    else:
        existing_gaps = (
            db.query(models.SkillGap)
            .filter(models.SkillGap.analysis_id == analysis.analysis_id)
            .order_by(models.SkillGap.gap_id.asc())
            .all()
        )
        gap_items = [
            schemas.SkillGapItem(
                gap_id=sg.gap_id,
                skill_name=sg.skill_name,
                status=sg.status,
                priority=sg.priority,
            )
            for sg in existing_gaps
        ]

    db.commit()
    db.refresh(analysis)
    return analysis, gap_items


def replace_learning_roadmap(
    db: Session,
    user_id: int,
    job_id: int,
    roadmap_steps: list[Any],
) -> list[models.LearningRoadmap]:
    """Replace existing roadmap steps for (user_id, job_id) to prevent duplicate roadmap rows."""
    db.query(models.LearningRoadmap).filter(
        models.LearningRoadmap.user_id == user_id,
        models.LearningRoadmap.job_id == job_id,
    ).delete()

    saved_steps: list[models.LearningRoadmap] = []
    for idx, step in enumerate(roadmap_steps, start=1):
        status_val = getattr(step, "status", "pending")
        if status_val not in ("pending", "in_progress", "completed"):
            status_val = "pending"
        roadmap_step = models.LearningRoadmap(
            user_id=user_id,
            job_id=job_id,
            skill_name=step.skill_name,
            resource=serialize_roadmap_resource(step),
            step_order=idx,
            status=status_val,
            created_at=_now_iso(),
        )
        db.add(roadmap_step)
        saved_steps.append(roadmap_step)

    db.commit()
    for step in saved_steps:
        db.refresh(step)
    return saved_steps


def build_analysis_response(
    db: Session,
    analysis: models.ResumeAnalysis,
    resume: Optional[models.Resume] = None,
    job: Optional[models.JobRole] = None,
) -> schemas.ResumeAnalysisResponse:
    """Build a complete ResumeAnalysisResponse from persisted DB records."""
    if resume is None:
        resume = db.query(models.Resume).filter(models.Resume.resume_id == analysis.resume_id).first()
    if job is None:
        job = db.query(models.JobRole).filter(models.JobRole.job_id == analysis.job_id).first()

    gaps = (
        db.query(models.SkillGap)
        .filter(models.SkillGap.analysis_id == analysis.analysis_id)
        .order_by(models.SkillGap.gap_id.asc())
        .all()
    )
    return schemas.ResumeAnalysisResponse(
        analysis_id=analysis.analysis_id,
        resume_id=analysis.resume_id,
        job_id=analysis.job_id,
        resume_file_name=resume.file_name if resume else None,
        job_title=job.job_title if job else None,
        match_score=analysis.match_score,
        strengths=analysis.strengths,
        weaknesses=analysis.weaknesses,
        suggestions=analysis.suggestions,
        skill_gaps=[
            schemas.SkillGapItem(
                gap_id=g.gap_id,
                skill_name=g.skill_name,
                status=g.status,
                priority=g.priority,
            )
            for g in gaps
        ],
        analyzed_at=analysis.analyzed_at,
    )


def serialize_interview_feedback(evaluation: Any) -> str:
    """Serialize AI evaluation feedback, rubric breakdown, and lists cleanly into Interview_practice.feedback."""
    rubric_obj = getattr(evaluation, "rubric_breakdown", None)
    rubric_payload = (
        rubric_obj.model_dump()
        if hasattr(rubric_obj, "model_dump")
        else rubric_obj
        if isinstance(rubric_obj, dict)
        else None
    )
    assessments_payload = [
        item.model_dump() if hasattr(item, "model_dump") else dict(item)
        for item in (getattr(evaluation, "concept_assessments", []) or [])
        if isinstance(item, dict) or hasattr(item, "model_dump")
    ]
    payload = {
        "feedback": getattr(evaluation, "feedback", ""),
        "strengths": list(getattr(evaluation, "strengths", []) or []),
        "missing_concepts": list(getattr(evaluation, "missing_concepts", []) or []),
        "improvement_suggestions": list(
            getattr(evaluation, "improvement_suggestions", None)
            or getattr(evaluation, "improvements", [])
            or []
        ),
        "rubric_breakdown": rubric_payload,
        "concept_assessments": assessments_payload,
    }
    return json.dumps(payload)


def parse_interview_feedback(raw_feedback: Optional[str]) -> dict[str, Any]:
    """Parse Interview_practice.feedback from JSON payload or plain text."""
    if not raw_feedback:
        return {
            "feedback": None,
            "strengths": [],
            "missing_concepts": [],
            "improvement_suggestions": [],
            "rubric_breakdown": None,
            "concept_assessments": [],
        }
    stripped = raw_feedback.strip()
    if stripped.startswith("{"):
        try:
            data = json.loads(stripped)
            if isinstance(data, dict) and "feedback" in data:
                return {
                    "feedback": data.get("feedback"),
                    "strengths": data.get("strengths") or [],
                    "missing_concepts": data.get("missing_concepts") or [],
                    "improvement_suggestions": data.get("improvement_suggestions") or [],
                    "rubric_breakdown": data.get("rubric_breakdown"),
                    "concept_assessments": data.get("concept_assessments") or [],
                }
        except json.JSONDecodeError:
            pass
    return {
        "feedback": raw_feedback,
        "strengths": [],
        "missing_concepts": [],
        "improvement_suggestions": [],
        "rubric_breakdown": None,
        "concept_assessments": [],
    }


def interview_model_to_schema(
    db: Session,
    interview: models.InterviewPractice,
) -> schemas.InterviewPracticeResponse:
    job = (
        db.query(models.JobRole).filter(models.JobRole.job_id == interview.job_id).first()
        if interview.job_id is not None
        else None
    )
    parsed = parse_interview_feedback(interview.feedback)
    return schemas.InterviewPracticeResponse(
        interview_id=interview.interview_id,
        user_id=interview.user_id,
        job_id=interview.job_id,
        job_title=job.job_title if job else None,
        question=interview.question,
        answer=interview.answer,
        feedback=parsed["feedback"],
        strengths=parsed["strengths"],
        missing_concepts=parsed["missing_concepts"],
        improvement_suggestions=parsed["improvement_suggestions"],
        rubric_breakdown=parsed["rubric_breakdown"],
        concept_assessments=parsed["concept_assessments"],
        score=interview.score,
        created_at=interview.created_at,
    )
