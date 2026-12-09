"""Regression tests for conservative resume validation and persistence boundaries."""

import io
import json
from unittest.mock import MagicMock, patch

import docx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app import models
from backend.app.database import get_db
from backend.app.database_base import Base
from backend.app.main import app
from backend.app.services.file_service import (
    ResumeExtractionError,
    extract_text_from_docx_bytes,
    extract_text_from_pdf_bytes,
    validate_resume_text,
)


def _pdf_with_text(text: str) -> bytes:
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT\n/F1 10 Tf\n40 750 Td\n({escaped}) Tj\nET\n".encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"endstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    output = io.BytesIO()
    output.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(output.tell())
        output.write(obj)
    xref_offset = output.tell()
    output.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for offset in offsets[1:]:
        output.write(f"{offset:010d} 00000 n \n".encode("latin-1"))
    output.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode("latin-1")
    )
    return output.getvalue()


def _docx_with_text(text: str) -> bytes:
    document = docx.Document()
    for line in text.split("\n"):
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _candidate_text() -> str:
    return (
        "Avery Student\nEducation: Bachelor of Computer Science, North Valley University, 2026.\n"
        "Projects: Built a Python and SQL course planner with a team. Skills: Python, SQL, Git.\n"
        "Coursework: databases, algorithms, and software engineering."
    )


def _mock_router(prompt: str, **kwargs) -> str:
    if "RESUME TEXT:" in prompt:
        return json.dumps({
            "technical_skills": [], "soft_skills": [], "tools_technologies": [],
            "education": [{"degree": "BSc Computer Science", "institution": "North Valley University"}],
            "work_experience": [], "internships": [],
            "projects": [{"name": "Course planner", "description": "Built with Python"}],
            "certifications": [], "missing_information": [],
        })
    return json.dumps({
        "job_title": "Backend Developer",
        "required_technical_skills": [
            {"skill_name": "Python", "evidence": "Python", "is_required": True, "category": "technical"}
        ],
        "preferred_technical_skills": [], "soft_skills": [], "education_requirements": [],
        "experience_requirements": [], "responsibilities": [], "tools_technologies": [],
        "important_qualifications": [], "missing_information": [],
    })


@pytest.fixture()
def isolated_api():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client, testing_session
    app.dependency_overrides.pop(get_db, None)
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _user_and_headers(client: TestClient) -> dict[str, str]:
    register = client.post(
        "/api/auth/register",
        json={"email": "resume-check@example.com", "full_name": "Avery Student", "password": "password123"},
    )
    assert register.status_code == 201, register.text
    login = client.post(
        "/api/auth/login",
        json={"email": "resume-check@example.com", "password": "password123"},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _upload_resume(client: TestClient, headers: dict[str, str], contents: bytes) -> int:
    response = client.post(
        "/api/resumes/upload",
        files={"file": ("candidate.pdf", io.BytesIO(contents), "application/pdf")},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["resume_id"]


def _counts(session_factory) -> tuple[int, int, int]:
    with session_factory() as session:
        return (
            session.query(func.count(models.ResumeAnalysis.analysis_id)).scalar(),
            session.query(func.count(models.SkillGap.gap_id)).scalar(),
            session.query(func.count(models.LearningRoadmap.roadmap_id)).scalar(),
        )


def test_text_gate_rejects_non_resume_and_short_or_irrelevant_text() -> None:
    invalid_documents = [
        "Quarterly report: revenue increased across the region after the product launch. "
        "The report reviews operations, customer demand, budgets, and projected market growth.",
        "lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt",
        "Education projects skills",
    ]
    for document in invalid_documents:
        with pytest.raises(ResumeExtractionError):
            validate_resume_text(document)


def test_fresher_resume_without_work_experience_is_accepted_by_pdf_and_docx() -> None:
    text = _candidate_text()
    assert "Projects" in extract_text_from_pdf_bytes(_pdf_with_text(text))
    assert "Education" in extract_text_from_docx_bytes(_docx_with_text(text))


def test_invalid_resume_fails_analysis_and_roadmap_without_persistence(isolated_api) -> None:
    client, session_factory = isolated_api
    headers = _user_and_headers(client)
    resume_id = _upload_resume(
        client,
        headers,
        _pdf_with_text(
            "Quarterly report: revenue increased across the region after the product launch. "
            "The report reviews operations, customer demand, budgets, and projected market growth."
        ),
    )
    jobs = client.get("/api/jobs?q=Backend", headers=headers)
    assert jobs.status_code == 200 and jobs.json()
    job_id = jobs.json()[0]["job_id"]

    with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as provider_factory:
        provider = MagicMock()
        provider.generate_text.side_effect = _mock_router
        provider_factory.return_value = provider
        readiness = client.post(f"/api/analysis/readiness/{resume_id}/{job_id}", headers=headers)
        roadmap = client.post(f"/api/roadmap/generate/{resume_id}/{job_id}", headers=headers)

    assert readiness.status_code == 422, readiness.text
    assert "resume" in readiness.json()["detail"].lower()
    assert roadmap.status_code == 422, roadmap.text
    assert _counts(session_factory) == (0, 0, 0)


def test_empty_ai_extraction_rejected_without_analysis_or_roadmap(isolated_api) -> None:
    client, session_factory = isolated_api
    headers = _user_and_headers(client)
    resume_id = _upload_resume(client, headers, _pdf_with_text(_candidate_text()))
    job_id = client.get("/api/jobs?q=Backend", headers=headers).json()[0]["job_id"]

    with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as provider_factory:
        provider = MagicMock()
        provider.generate_text.return_value = json.dumps({})
        provider_factory.return_value = provider
        readiness = client.post(f"/api/analysis/readiness/{resume_id}/{job_id}", headers=headers)
        roadmap = client.post(f"/api/roadmap/generate/{resume_id}/{job_id}", headers=headers)

    assert readiness.status_code == 422, readiness.text
    assert roadmap.status_code == 422, roadmap.text
    assert _counts(session_factory) == (0, 0, 0)


def test_valid_fresher_resume_can_complete_analysis_without_experience(isolated_api) -> None:
    client, session_factory = isolated_api
    headers = _user_and_headers(client)
    resume_id = _upload_resume(client, headers, _pdf_with_text(_candidate_text()))
    job_id = client.get("/api/jobs?q=Backend", headers=headers).json()[0]["job_id"]

    with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as provider_factory:
        provider = MagicMock()
        provider.generate_text.side_effect = _mock_router
        provider_factory.return_value = provider
        response = client.post(f"/api/analysis/readiness/{resume_id}/{job_id}", headers=headers)

    assert response.status_code == 200, response.text
    assert response.json()["analysis_id"]
    analysis_count, gap_count, _ = _counts(session_factory)
    assert analysis_count == 1
    assert gap_count > 0


def test_ai_provider_failure_does_not_create_analysis_or_skill_gaps(isolated_api) -> None:
    client, session_factory = isolated_api
    headers = _user_and_headers(client)
    resume_id = _upload_resume(client, headers, _pdf_with_text(_candidate_text()))
    job_id = client.get("/api/jobs?q=Backend", headers=headers).json()[0]["job_id"]

    from backend.app.ai.exceptions import NetworkError

    with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as provider_factory:
        provider_factory.side_effect = NetworkError("mock provider unavailable")
        response = client.post(f"/api/analysis/readiness/{resume_id}/{job_id}", headers=headers)

    assert response.status_code == 503
    assert _counts(session_factory) == (0, 0, 0)
