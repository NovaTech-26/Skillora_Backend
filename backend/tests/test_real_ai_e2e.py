"""Real Cloud AI end-to-end verification tests (skipped unless a real API key is configured)."""

import io
import os
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.database import get_db
from backend.app.database_base import Base
from backend.app.main import app

load_dotenv()


def _has_real_ai_key() -> bool:
    for key_name in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "NVIDIA_API_KEY"):
        val = os.getenv(key_name, "").strip()
        if val and not val.startswith("MY_"):
            return True
    return False


pytestmark = pytest.mark.skipif(
    not _has_real_ai_key(),
    reason="Real cloud AI API key not configured in environment/.env",
)


def _make_minimal_pdf(text: str) -> bytes:
    stream_body = f"BT\n/F1 12 Tf\n72 720 Td\n({text}) Tj\nET\n".encode("latin-1")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream_body)} >>\nstream\n".encode("latin-1")
        + stream_body
        + b"endstream\nendobj\n",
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


def test_real_cloud_ai_end_to_end_pipeline():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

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
    resume_id = None
    hdr = {}
    try:
        client.post(
            "/api/auth/register",
            json={"email": "real_ai@example.com", "full_name": "Real AI Student", "password": "password123"},
        )
        tok = client.post(
            "/api/auth/login",
            json={"email": "real_ai@example.com", "password": "password123"},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        up = client.post(
            "/api/resumes/upload",
            files={"file": ("real_cv.pdf", io.BytesIO(_make_minimal_pdf("Backend Python Developer with 2 years experience in FastAPI and SQL")), "application/pdf")},
            headers=hdr,
        )
        assert up.status_code == 201
        resume_id = up.json()["resume_id"]
        job_id = client.get("/api/jobs?q=Backend", headers=hdr).json()[0]["job_id"]

        res = client.post(f"/api/analysis/readiness/{resume_id}/{job_id}", headers=hdr)
        assert res.status_code == 200
        analysis_data = res.json()
        assert 0 <= analysis_data["match_score"] <= 100

        # Real AI roadmap generation (reusing persisted gaps) + step completion + dedup check
        rm = client.post(f"/api/roadmap/generate/{resume_id}/{job_id}", headers=hdr)
        assert rm.status_code == 200
        steps = rm.json()
        assert len(steps) >= 1
        upd = client.put(
            f"/api/roadmap/step/{steps[0]['roadmap_id']}",
            json={"status": "completed"},
            headers=hdr,
        )
        assert upd.status_code == 200 and upd.json()["status"] == "completed"

        # Real AI interview questions + rubric-scored evaluation + persistence across re-login
        qs = client.post(
            "/api/interview/questions",
            json={"job_id": job_id, "resume_id": resume_id, "num_questions": 2},
            headers=hdr,
        )
        assert qs.status_code == 200 and qs.json()["total_questions"] >= 1
        first_q = qs.json()["questions"][0]
        ev = client.post(
            "/api/interview/answer",
            json={
                "interview_id": first_q["interview_id"],
                "job_id": job_id,
                "question": first_q["question"],
                "answer": (
                    "For backend API reliability and SQL optimization, I inspect query plans with EXPLAIN ANALYZE, "
                    "add composite B-tree indexes on selective filter columns, enforce parameterized queries and auth checks, "
                    "and cache read-heavy endpoints in Redis with clear invalidation."
                ),
                "expected_points": first_q["expected_points"],
            },
            headers=hdr,
        )
        assert ev.status_code == 200
        ev_data = ev.json()
        assert 0 <= ev_data["score"] <= 100
        assert ev_data["rubric_breakdown"] is not None

        # Logout -> Re-login -> Verify persisted state
        assert client.post("/api/auth/logout", headers=hdr).status_code == 200
        tok2 = client.post(
            "/api/auth/login",
            json={"email": "real_ai@example.com", "password": "password123"},
        ).json()["access_token"]
        hdr2 = {"Authorization": f"Bearer {tok2}"}
        assert len(client.get("/api/analysis/history", headers=hdr2).json()) == 1
        assert len(client.get(f"/api/roadmap?job_id={job_id}", headers=hdr2).json()) == len(steps)
        assert len(client.get("/api/interview/history?answered_only=true", headers=hdr2).json()) == 1
        summary = client.get("/api/progress/summary", headers=hdr2).json()
        assert summary["resumes_count"] == 1
        assert summary["analyses_count"] == 1
        assert summary["interview_questions_answered"] == 1
    finally:
        if resume_id is not None and hdr:
            client.delete(f"/api/resumes/{resume_id}", headers=hdr)
        app.dependency_overrides.clear()
