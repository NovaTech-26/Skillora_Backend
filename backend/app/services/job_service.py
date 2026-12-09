"""Job role management service for Skillora backend."""

import json
from typing import Optional
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.app import models, schemas


DEFAULT_JOB_ROLES = [
    {
        "job_title": "Frontend Developer",
        "company": "Skillora Catalog",
        "job_description": (
            "We are seeking a Frontend Developer to build responsive web applications using React, "
            "TypeScript, and Tailwind CSS. You will collaborate with product designers to deliver "
            "accessible WCAG AA interfaces, manage client-side state cleanly, integrate REST APIs, "
            "write unit and integration tests with Jest or Vitest, and monitor web performance metrics. "
            "Familiarity with Git workflows, CI/CD pipelines, and modular design systems is strongly preferred."
        ),
        "required_skills": "React, TypeScript, JavaScript, CSS, HTML, REST APIs, Git, Testing, Web Accessibility",
    },
    {
        "job_title": "Backend Developer",
        "company": "Skillora Catalog",
        "job_description": (
            "We are hiring a Backend Developer proficient in Python or Node.js, SQL, PostgreSQL, and RESTful API design. "
            "You will design normalized database schemas, implement secure authentication and authorization, "
            "optimize slow SQL queries, introduce Redis caching, write automated integration tests, "
            "and containerize services using Docker."
        ),
        "required_skills": "Python, FastAPI, SQL, PostgreSQL, REST APIs, Authentication, Redis, Docker, Git",
    },
    {
        "job_title": "Full Stack Developer",
        "company": "Skillora Catalog",
        "job_description": (
            "Looking for a Full Stack Developer skilled in React, TypeScript, Node.js or Python, and PostgreSQL. "
            "Responsibilities include building end-to-end product features, designing shared API contracts, "
            "implementing authentication, writing automated tests, and deploying responsive web apps with clean CI/CD practices."
        ),
        "required_skills": "React, TypeScript, JavaScript, Python, Node.js, SQL, PostgreSQL, REST APIs, Docker, Git",
    },
    {
        "job_title": "Software Engineer",
        "company": "Skillora Catalog",
        "job_description": (
            "Seeking a Software Engineer with strong foundations in Data Structures, Algorithms, Object-Oriented Design, "
            "and at least one modern language (Python, Java, TypeScript, or C++). Candidates should be comfortable "
            "designing clean modular systems, working with SQL databases, writing unit tests, participating in code reviews, "
            "and reasoning about time and space complexity."
        ),
        "required_skills": "Data Structures, Algorithms, Python, Java, SQL, System Design, Unit Testing, Git",
    },
    {
        "job_title": "Data Analyst",
        "company": "Skillora Catalog",
        "job_description": (
            "We are looking for a Data Analyst with strong SQL, Excel, Python (pandas), and BI visualization skills "
            "(Tableau or Power BI). You will clean raw operational datasets, define reliable KPIs, analyze funnel conversion "
            "and retention cohorts, run basic A/B test evaluations, and present clear executive summaries to stakeholders."
        ),
        "required_skills": "SQL, Python, Pandas, Excel, Tableau, Power BI, Statistics, Data Visualization",
    },
    {
        "job_title": "Data Scientist",
        "company": "Skillora Catalog",
        "job_description": (
            "We are seeking a Data Scientist skilled in Python, SQL, scikit-learn, statistics, and machine learning "
            "experimentation. You will explore complex datasets, engineer predictive features, build and validate "
            "classification and regression models, prevent data leakage, evaluate precision/recall trade-offs, "
            "and communicate model limitations to engineering and product partners."
        ),
        "required_skills": "Python, SQL, Machine Learning, Scikit-Learn, Pandas, NumPy, Statistics, MLOps",
    },
    {
        "job_title": "UI/UX Designer",
        "company": "Skillora Catalog",
        "job_description": (
            "Seeking a UI/UX Designer experienced with Figma, wireframing, user research, usability testing, and "
            "responsive design systems. You will map user journeys, craft high-fidelity interfaces with strong typographic "
            "hierarchy and WCAG AA contrast, prototype micro-interactions, and collaborate closely with frontend engineers."
        ),
        "required_skills": "Figma, Wireframing, User Research, Usability Testing, Design Systems, Accessibility, Prototyping",
    },
    {
        "job_title": "Product Designer",
        "company": "Skillora Catalog",
        "job_description": (
            "We are looking for a Product Designer to own end-to-end user experiences across web and mobile. "
            "You should bring strong Figma systems skills, product strategy thinking, user research synthesis, "
            "interaction design craft, and fluency in product metrics while partnering closely with PMs and engineers."
        ),
        "required_skills": "Figma, Product Strategy, Interaction Design, User Research, Design Systems, Analytics",
    },
]


def parse_required_skills(required_skills: Optional[str]) -> list[str]:
    """Parse stored required_skills text (JSON array or comma/newline-separated) into a clean list."""
    if not required_skills or not required_skills.strip():
        return []
    raw = required_skills.strip()
    if raw.startswith("["):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                items = [str(item).strip() for item in parsed if str(item).strip()]
                return list(dict.fromkeys(items))
        except json.JSONDecodeError:
            pass
    parts = [part.strip() for part in raw.replace("\n", ",").split(",") if part.strip()]
    return list(dict.fromkeys(parts))


def ensure_default_job_roles(db: Session) -> None:
    """Ensure shared catalog job roles exist in Job_roles without duplicating existing records."""
    existing_titles = {
        row[0].strip().lower()
        for row in db.query(models.JobRole.job_title)
        .filter(models.JobRole.user_id.is_(None))
        .all()
        if row[0]
    }
    added = False
    for role in DEFAULT_JOB_ROLES:
        if role["job_title"].strip().lower() not in existing_titles:
            db.add(
                models.JobRole(
                    user_id=None,
                    job_title=role["job_title"],
                    company=role["company"],
                    job_description=role["job_description"],
                    required_skills=role["required_skills"],
                )
            )
            added = True
    if added:
        db.commit()


def list_available_job_roles(
    db: Session,
    user_id: int,
    search: Optional[str] = None,
) -> list[models.JobRole]:
    """List shared catalog roles and the student's own custom job roles."""
    ensure_default_job_roles(db)
    query = db.query(models.JobRole).filter(
        or_(models.JobRole.user_id == user_id, models.JobRole.user_id.is_(None))
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                models.JobRole.job_title.ilike(term),
                models.JobRole.company.ilike(term),
                models.JobRole.required_skills.ilike(term),
            )
        )
    return query.order_by(models.JobRole.user_id.is_(None).desc(), models.JobRole.job_id.asc()).all()


def get_accessible_job_role(db: Session, job_id: int, user_id: int) -> Optional[models.JobRole]:
    """Return a job role if it belongs to the user or is a shared catalog role."""
    ensure_default_job_roles(db)
    return (
        db.query(models.JobRole)
        .filter(
            models.JobRole.job_id == job_id,
            or_(models.JobRole.user_id == user_id, models.JobRole.user_id.is_(None)),
        )
        .first()
    )


def create_or_reuse_job_role(
    db: Session,
    user_id: int,
    job_data: schemas.JobRoleCreate,
) -> tuple[models.JobRole, bool]:
    """Create a custom job role or reuse an identical existing record for the user."""
    normalized_title = job_data.job_title.strip()
    normalized_company = job_data.company.strip() if job_data.company else None
    normalized_desc = job_data.job_description.strip()
    normalized_skills = job_data.required_skills.strip() if job_data.required_skills else None

    existing = (
        db.query(models.JobRole)
        .filter(
            models.JobRole.user_id == user_id,
            models.JobRole.job_title == normalized_title,
            models.JobRole.company == normalized_company,
            models.JobRole.job_description == normalized_desc,
        )
        .first()
    )
    if existing:
        if normalized_skills and not existing.required_skills:
            existing.required_skills = normalized_skills
            db.commit()
            db.refresh(existing)
        return existing, False

    job = models.JobRole(
        user_id=user_id,
        job_title=normalized_title,
        company=normalized_company,
        job_description=normalized_desc,
        required_skills=normalized_skills,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job, True
