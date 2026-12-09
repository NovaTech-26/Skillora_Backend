"""Phase 5 tests for temporary resume processing, cleanup, and post-deletion workflows."""

import io
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app import models
from backend.app.ai.exceptions import NetworkError
from backend.app.database import get_db
from backend.app.database_base import Base
from backend.app.main import app


def _make_pdf(text: str) -> bytes:
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT\n/F1 11 Tf\n40 740 Td\n({escaped}) Tj\nET\n".encode("latin-1")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"endstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.write(
        f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return buf.getvalue()


_VALID_RESUME_PDF = _make_pdf(
    "Jane Doe Resume. Education: B.Tech Computer Science, NIT. Skills: Python, FastAPI, SQL, Docker. Experience: Backend Developer Intern."
)


def _mock_ai(prompt: str, **kwargs) -> str:
    if "RESUME TEXT:" in prompt:
        return json.dumps({
            "technical_skills": [
                {"skill_name": "Python", "evidence": "Python, FastAPI, SQL", "category": "technical"},
            ],
            "soft_skills": [],
            "tools_technologies": [
                {"skill_name": "Docker", "evidence": "Docker", "category": "tool"},
            ],
            "education": [{"degree": "B.Tech Computer Science", "institution": "NIT"}],
            "work_experience": [],
            "internships": [
                {
                    "title": "Backend Developer Intern",
                    "company": "Acme",
                    "start_date": "2025-01",
                    "end_date": "2025-06",
                    "is_internship": True,
                    "description": "Built APIs",
                }
            ],
            "projects": [],
            "certifications": [],
            "missing_information": [],
        })
    if "roadmap_steps" in prompt:
        return json.dumps({
            "roadmap_steps": [
                {
                    "skill_name": "PostgreSQL",
                    "step_order": 1,
                    "learning_objective": "Learn PostgreSQL indexing",
                    "estimated_duration_hours": 4.0,
                    "resources": [],
                    "status": "pending",
                    "prerequisites": ["SQL"],
                }
            ]
        })
    return json.dumps({
        "job_title": "Backend Developer",
        "required_technical_skills": [
            {"skill_name": "Python", "evidence": "Python", "is_required": True, "category": "technical"},
            {"skill_name": "PostgreSQL", "evidence": "PostgreSQL", "is_required": True, "category": "technical"},
        ],
        "preferred_technical_skills": [],
        "soft_skills": [],
        "education_requirements": [],
        "experience_requirements": [],
        "responsibilities": [],
        "tools_technologies": [],
        "important_qualifications": [],
        "missing_information": [],
    })


@pytest.fixture()
def temp_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    upload_dir = tmp_path / "tmp_resumes"
    monkeypatch.setenv("SKILLORA_UPLOAD_ROOT", str(upload_dir))

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_conn, _):
        dbapi_conn.cursor().execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client, TestingSession, upload_dir
    app.dependency_overrides.clear()


def _auth_header(client: TestClient, email: str, name: str) -> dict[str, str]:
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": name, "password": "password123"},
    )
    assert reg.status_code == 201
    tok = client.post(
        "/api/auth/login",
        json={"email": email, "password": "password123"},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def test_readiness_upload_cleans_temp_file_preserves_history_and_roadmap(temp_env) -> None:
    client, session_factory, upload_dir = temp_env
    hdr = _auth_header(client, "p5ok@example.com", "Phase Five")
    job_id = client.get("/api/jobs?q=Backend", headers=hdr).json()[0]["job_id"]

    with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
        mock_provider = MagicMock()
        mock_provider.generate_text.side_effect = _mock_ai
        mock_factory.return_value = mock_provider

        res = client.post(
            "/api/analysis/readiness-upload",
            files={"file": ("jane_cv.pdf", io.BytesIO(_VALID_RESUME_PDF), "application/pdf")},
            data={"job_id": str(job_id)},
            headers=hdr,
        )
        assert res.status_code == 200, res.text
        data = res.json()
        resume_id = data["resume_id"]
        analysis_id = data["analysis_id"]
        assert data["resume_file_name"] == "jane_cv.pdf"
        assert len(data["skill_gaps"]) == 2

        # Temp directory must have zero leftover files
        leftovers = list(upload_dir.rglob("*")) if upload_dir.exists() else []
        assert leftovers == []

        # Re-running with same file + job does not duplicate Resume or Resume_analysis rows
        res2 = client.post(
            "/api/analysis/readiness-upload",
            files={"file": ("jane_cv.pdf", io.BytesIO(_VALID_RESUME_PDF), "application/pdf")},
            data={"job_id": str(job_id)},
            headers=hdr,
        )
        assert res2.status_code == 200
        assert res2.json()["resume_id"] == resume_id
        assert res2.json()["analysis_id"] == analysis_id

        with session_factory() as db:
            assert db.query(func.count(models.Resume.resume_id)).scalar() == 1
            assert db.query(func.count(models.ResumeAnalysis.analysis_id)).scalar() == 1

        # Roadmap generation works without original file by reusing persisted gaps
        rm = client.post(f"/api/roadmap/generate/{resume_id}/{job_id}", headers=hdr)
        assert rm.status_code == 200, rm.text
        assert len(rm.json()) == 1
        assert rm.json()[0]["skill_name"] == "PostgreSQL"

    # Saved analysis history & metadata remain intact after temp file deletion
    history = client.get("/api/analysis/history", headers=hdr)
    assert history.status_code == 200 and len(history.json()) == 1
    assert history.json()[0]["analysis_id"] == analysis_id
    detail = client.get(f"/api/analysis/{analysis_id}", headers=hdr)
    assert detail.status_code == 200 and len(detail.json()["skill_gaps"]) == 2

    # Preview text gracefully asks user to upload again when temp file is gone
    preview = client.get(f"/api/resumes/{resume_id}/text", headers=hdr)
    assert preview.status_code == 422
    assert "upload" in preview.json()["detail"].lower()


def test_readiness_upload_cleans_temp_file_on_validation_and_ai_failures(temp_env) -> None:
    client, session_factory, upload_dir = temp_env
    hdr = _auth_header(client, "p5fail@example.com", "Phase Five Fail")
    job_id = client.get("/api/jobs?q=Backend", headers=hdr).json()[0]["job_id"]

    # 1. Corrupted PDF fails extraction (422), leaves 0 temp files and 0 DB rows
    bad_pdf = client.post(
        "/api/analysis/readiness-upload",
        files={"file": ("corrupt.pdf", io.BytesIO(b"%PDF-1.4 bad bytes"), "application/pdf")},
        data={"job_id": str(job_id)},
        headers=hdr,
    )
    assert bad_pdf.status_code == 422
    assert (list(upload_dir.rglob("*")) if upload_dir.exists() else []) == []

    # 2. AI failure (503) cleans temp file in finally and persists 0 Resume / Analysis rows
    with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
        mock_factory.side_effect = NetworkError("provider unreachable")
        ai_fail = client.post(
            "/api/analysis/readiness-upload",
            files={"file": ("valid.pdf", io.BytesIO(_VALID_RESUME_PDF), "application/pdf")},
            data={"job_id": str(job_id)},
            headers=hdr,
        )
        assert ai_fail.status_code == 503
        assert (list(upload_dir.rglob("*")) if upload_dir.exists() else []) == []

    with session_factory() as db:
        assert db.query(func.count(models.Resume.resume_id)).scalar() == 0
        assert db.query(func.count(models.ResumeAnalysis.analysis_id)).scalar() == 0


def test_readiness_upload_enforces_auth_and_ownership(temp_env) -> None:
    client, _, upload_dir = temp_env
    hdr1 = _auth_header(client, "owner@example.com", "Owner User")
    hdr2 = _auth_header(client, "other@example.com", "Other User")
    job_id = client.get("/api/jobs?q=Backend", headers=hdr1).json()[0]["job_id"]

    # Unauthenticated request rejected
    unauth = client.post(
        "/api/analysis/readiness-upload",
        files={"file": ("cv.pdf", io.BytesIO(_VALID_RESUME_PDF), "application/pdf")},
        data={"job_id": str(job_id)},
    )
    assert unauth.status_code == 401

    with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
        mock_provider = MagicMock()
        mock_provider.generate_text.side_effect = _mock_ai
        mock_factory.return_value = mock_provider
        ok = client.post(
            "/api/analysis/readiness-upload",
            files={"file": ("cv.pdf", io.BytesIO(_VALID_RESUME_PDF), "application/pdf")},
            data={"job_id": str(job_id)},
            headers=hdr1,
        )
        assert ok.status_code == 200
        owner_resume_id = ok.json()["resume_id"]

        # User 2 cannot attach User 1's resume_id
        cross_user = client.post(
            "/api/analysis/readiness-upload",
            files={"file": ("cv.pdf", io.BytesIO(_VALID_RESUME_PDF), "application/pdf")},
            data={"job_id": str(job_id), "resume_id": str(owner_resume_id)},
            headers=hdr2,
        )
        assert cross_user.status_code == 404
        assert (list(upload_dir.rglob("*")) if upload_dir.exists() else []) == []


def test_readiness_upload_enforces_exact_2_5_mb_limit(temp_env) -> None:
    client, session_factory, upload_dir = temp_env
    hdr = _auth_header(client, "p5limit@example.com", "Phase Five Limit")
    job_id = client.get("/api/jobs?q=Backend", headers=hdr).json()[0]["job_id"]

    # 1. File > 2.5 MB (2,621,441 bytes) is rejected with HTTP 413 and leaves 0 files / 0 DB rows
    oversized = b"%PDF-1.4\n" + (b"x" * (2_621_441 - 9))
    assert len(oversized) == 2_621_441
    too_big = client.post(
        "/api/analysis/readiness-upload",
        files={"file": ("oversized.pdf", io.BytesIO(oversized), "application/pdf")},
        data={"job_id": str(job_id)},
        headers=hdr,
    )
    assert too_big.status_code == 413
    assert too_big.json()["detail"] == "Maximum resume file size is 2.5 MB."
    assert (list(upload_dir.rglob("*")) if upload_dir.exists() else []) == []
    with session_factory() as db:
        assert db.query(func.count(models.Resume.resume_id)).scalar() == 0

    # 2. File of exactly 2.5 MB (2,621,440 bytes) succeeds and cleans up temp file
    pad_len = 2_621_440 - len(_VALID_RESUME_PDF)
    exact_pdf = _VALID_RESUME_PDF + (b" " * pad_len)
    assert len(exact_pdf) == 2_621_440
    with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
        mock_provider = MagicMock()
        mock_provider.generate_text.side_effect = _mock_ai
        mock_factory.return_value = mock_provider

        ok = client.post(
            "/api/analysis/readiness-upload",
            files={"file": ("exact_2_5mb.pdf", io.BytesIO(exact_pdf), "application/pdf")},
            data={"job_id": str(job_id)},
            headers=hdr,
        )
        assert ok.status_code == 200, ok.text
        assert ok.json()["resume_file_name"] == "exact_2_5mb.pdf"
        assert (list(upload_dir.rglob("*")) if upload_dir.exists() else []) == []
