"""Phase 4 comprehensive backend tests (mocked AI provider, isolated SQLite DB)."""

import io
import json
from unittest.mock import MagicMock, patch

import docx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.exceptions import (
    AuthenticationError,
    MalformedResponseError,
    NetworkError,
    RateLimitError,
    TimeoutError as AITimeoutError,
)
from backend.app.database import get_db
from backend.app.database_base import Base
from backend.app.main import app
from backend.app.services.file_service import (
    ResumeExtractionError,
    extract_text_from_docx_bytes,
    extract_text_from_pdf_bytes,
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


def _make_docx_bytes(paragraphs: list[str], table_rows: list[list[str]] | None = None) -> bytes:
    doc = docx.Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    if table_rows:
        tbl = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, val in enumerate(row):
                tbl.cell(r_idx, c_idx).text = val
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.fixture()
def isolated_client():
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
    uploaded_resume_ids: list[tuple[int, dict[str, str]]] = []
    client = TestClient(app)
    yield client, uploaded_resume_ids
    for resume_id, hdr in uploaded_resume_ids:
        client.delete(f"/api/resumes/{resume_id}", headers=hdr)
    app.dependency_overrides.clear()


def _register_and_login(client: TestClient, email: str, full_name: str, password: str = "password123") -> tuple[int, dict[str, str]]:
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )
    assert reg.status_code == 201, reg.text
    user_id = reg.json()["user_id"]
    tok = client.post("/api/auth/login", json={"email": email, "password": password}).json()["access_token"]
    return user_id, {"Authorization": f"Bearer {tok}"}


def _mock_ai_router(prompt: str, **kwargs) -> str:
    if "RESUME TEXT:" in prompt:
        return json.dumps({
            "technical_skills": [
                {"skill_name": "Python", "evidence": "Python FastAPI SQL Docker", "category": "technical"},
                {"skill_name": "FastAPI", "evidence": "FastAPI", "category": "technical"},
            ],
            "soft_skills": [
                {"skill_name": "Communication", "evidence": "Led team meetings", "category": "soft"},
            ],
            "tools_technologies": [
                {"skill_name": "Docker", "evidence": "Docker", "category": "tool"},
            ],
            "education": [
                {"degree": "B.Tech in Computer Science", "institution": "NIT", "graduation_year": 2026}
            ],
            "work_experience": [
                {
                    "title": "Backend Intern",
                    "company": "Acme",
                    "start_date": "2024-01",
                    "end_date": "2025-01",
                    "is_internship": False,
                    "description": "Built Python APIs",
                }
            ],
            "internships": [],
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
                    "learning_objective": "Master indexing and EXPLAIN ANALYZE",
                    "estimated_duration_hours": 4.0,
                    "resources": [
                        {
                            "title": "PostgreSQL Official Docs",
                            "url": "https://www.postgresql.org/docs/",
                            "resource_type": "documentation",
                            "is_free": True,
                        }
                    ],
                    "status": "pending",
                    "prerequisites": ["SQL"],
                },
                {
                    "skill_name": "Redis",
                    "step_order": 1,
                    "learning_objective": "Implement cache-aside patterns",
                    "estimated_duration_hours": 3.0,
                    "resources": [],
                    "status": "pending",
                    "prerequisites": [],
                },
            ]
        })
    if "interview questions" in prompt:
        return json.dumps({
            "questions": [
                {
                    "question_id": 1,
                    "question": "How do you optimize a slow PostgreSQL query?",
                    "category": "Technical",
                    "difficulty": "Medium",
                    "expected_answer_points": ["EXPLAIN ANALYZE", "Indexes", "Query plan"],
                    "skill_tags": ["PostgreSQL", "SQL"],
                    "follow_up_hints": ["What is index bloat?"],
                },
                {
                    "question_id": 2,
                    "question": "Describe a time you resolved a difficult bug under time pressure.",
                    "category": "Behavioral",
                    "difficulty": "Easy",
                    "expected_answer_points": ["Root cause", "Communication", "Postmortem"],
                    "skill_tags": ["Communication"],
                    "follow_up_hints": [],
                },
            ]
        })
    if "Evaluate the candidate" in prompt:
        return json.dumps({
            "rubric": {
                "technical_accuracy": 90.0,
                "concept_coverage": 83.3,
                "depth_and_tradeoffs": 80.0,
                "clarity_and_structure": 90.0,
            },
            "concept_assessments": [
                {"concept": "EXPLAIN ANALYZE", "status": "covered", "evidence": "Mentioned EXPLAIN ANALYZE"},
                {"concept": "Indexes", "status": "covered", "evidence": "Explained B-tree indexes"},
                {"concept": "Query plan", "status": "partial", "evidence": "Implied plan inspection"},
            ],
            "score": 86.0,
            "feedback": "Clear explanation covering EXPLAIN ANALYZE and B-tree indexes.",
            "strengths": ["Mentioned EXPLAIN ANALYZE", "Explained B-tree indexes"],
            "missing_concepts": ["Query plan"],
            "improvement_suggestions": ["Discuss sequential scan vs index scan"],
        })
    # Job description analysis (evidence must appear verbatim in Backend Developer JD)
    return json.dumps({
        "job_title": "Backend Developer",
        "required_technical_skills": [
            {"skill_name": "Python", "evidence": "Python", "is_required": True, "category": "technical"},
            {"skill_name": "PostgreSQL", "evidence": "PostgreSQL", "is_required": True, "category": "technical"},
        ],
        "preferred_technical_skills": [
            {"skill_name": "Redis", "evidence": "Redis", "is_required": False, "category": "technical"},
        ],
        "soft_skills": [],
        "education_requirements": [],
        "experience_requirements": [],
        "responsibilities": [],
        "tools_technologies": [
            {"skill_name": "Docker", "evidence": "Docker", "is_required": True, "category": "tool"},
        ],
        "important_qualifications": [],
        "missing_information": [],
    })


class TestResumeExtractionStage1:
    def test_pdf_and_docx_extraction_and_error_handling(self, isolated_client):
        client, tracked = isolated_client
        _, hdr = _register_and_login(client, "r1@example.com", "Resume One")

        pdf_bytes = _make_minimal_pdf(
            "Jane Doe Resume. Education: B.Tech Computer Science, NIT. Skills: Python, FastAPI, SQL, Docker. Experience: Backend Intern, Led team meetings and built Python APIs."
        )
        assert "Python, FastAPI" in extract_text_from_pdf_bytes(pdf_bytes)

        docx_bytes = _make_docx_bytes(
            [
                "Jane Doe Resume",
                "Education: B.Tech in Computer Science, NIT, 2026.",
                "Experience: Backend Developer Intern building scalable APIs and database services.",
            ],
            [["Python", "PostgreSQL"]],
        )
        extracted_docx = extract_text_from_docx_bytes(docx_bytes)
        assert "Jane Doe" in extracted_docx and "PostgreSQL" in extracted_docx

        with pytest.raises(ResumeExtractionError):
            extract_text_from_pdf_bytes(b"%PDF-corrupted")
        with pytest.raises(ResumeExtractionError):
            extract_text_from_docx_bytes(b"PK\x03\x04corrupted")
        with pytest.raises(ResumeExtractionError):
            extract_text_from_docx_bytes(_make_docx_bytes([]))

        up = client.post(
            "/api/resumes/upload",
            files={"file": ("cv.docx", io.BytesIO(docx_bytes), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            headers=hdr,
        )
        assert up.status_code == 201
        rid = up.json()["resume_id"]
        tracked.append((rid, hdr))

        txt_res = client.get(f"/api/resumes/{rid}/text", headers=hdr)
        assert txt_res.status_code == 200
        assert "PostgreSQL" in txt_res.json()["extracted_text"]

        # Corrupted PDF upload -> 422 on text extraction
        bad_up = client.post(
            "/api/resumes/upload",
            files={"file": ("bad.pdf", io.BytesIO(b"%PDF-1.4 bad bytes"), "application/pdf")},
            headers=hdr,
        )
        assert bad_up.status_code == 201
        bad_id = bad_up.json()["resume_id"]
        tracked.append((bad_id, hdr))
        assert client.get(f"/api/resumes/{bad_id}/text", headers=hdr).status_code == 422


class TestJobRolesStage2:
    def test_catalog_custom_reuse_and_permissions(self, isolated_client):
        client, _ = isolated_client
        _, hdr1 = _register_and_login(client, "j1@example.com", "Job User 1")
        _, hdr2 = _register_and_login(client, "j2@example.com", "Job User 2")

        jobs = client.get("/api/jobs", headers=hdr1).json()
        assert len(jobs) == 8
        cat_id = jobs[0]["job_id"]
        assert client.put(f"/api/jobs/{cat_id}", json={"job_title": "X"}, headers=hdr1).status_code == 403
        assert client.delete(f"/api/jobs/{cat_id}", headers=hdr1).status_code == 403

        payload = {
            "job_title": "Data Engineer",
            "company": "DataCo",
            "job_description": "Build ETL pipelines with Python and SQL.",
            "required_skills": "Python, SQL, Airflow",
        }
        c1 = client.post("/api/jobs", json=payload, headers=hdr1)
        c2 = client.post("/api/jobs", json=payload, headers=hdr1)
        assert c1.status_code == 201 and c1.json()["job_id"] == c2.json()["job_id"]
        custom_id = c1.json()["job_id"]

        # User 2 cannot access, update, or delete User 1's custom job
        assert client.get(f"/api/jobs/{custom_id}", headers=hdr2).status_code == 404
        assert client.put(f"/api/jobs/{custom_id}", json={"company": "Evil"}, headers=hdr2).status_code == 404
        assert client.delete(f"/api/jobs/{custom_id}", headers=hdr2).status_code == 404


class TestEndToEndAndOwnershipStage9_10:
    def test_full_student_workflow_and_persistence_across_relogin(self, isolated_client):
        client, tracked = isolated_client

        # Register -> Login
        user1_id, hdr1 = _register_and_login(client, "student1@example.com", "Student One", "secret123")
        _, hdr2 = _register_and_login(client, "student2@example.com", "Student Two", "secret123")

        # Verify empty real progress before activity
        s0 = client.get("/api/progress/summary", headers=hdr1).json()
        assert s0["resumes_count"] == 0 and s0["analyses_count"] == 0

        # Upload Resume
        pdf_bytes = _make_minimal_pdf(
            "Jane Doe Resume. Education: B.Tech Computer Science, NIT. Skills: Python, FastAPI, SQL, Docker. Experience: Backend Intern, Led team meetings and built Python APIs."
        )
        up = client.post(
            "/api/resumes/upload",
            files={"file": ("student1_cv.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            headers=hdr1,
        )
        assert up.status_code == 201
        resume_id = up.json()["resume_id"]
        tracked.append((resume_id, hdr1))

        # Select Job
        backend_jobs = client.get("/api/jobs?q=Backend", headers=hdr1).json()
        job_id = backend_jobs[0]["job_id"]

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.side_effect = _mock_ai_router
            mock_factory.return_value = mock_provider

            # AI Analysis (Resume + Job + Match + Career Score + Skill Gaps)
            r_ext = client.post(f"/api/analysis/resume/{resume_id}", headers=hdr1)
            assert r_ext.status_code == 200
            r_job = client.post(f"/api/analysis/job/{job_id}", headers=hdr1)
            assert r_job.status_code == 200
            r_match = client.post(f"/api/analysis/match/{resume_id}/{job_id}", headers=hdr1)
            assert r_match.status_code == 200
            r_ready = client.post(f"/api/analysis/readiness/{resume_id}/{job_id}", headers=hdr1)
            assert r_ready.status_code == 200
            ready_data = r_ready.json()
            analysis_id = ready_data["analysis_id"]
            assert ready_data["analysis_id"] == r_match.json()["analysis_id"]  # No duplicate analysis rows
            assert 0 <= ready_data["match_score"] <= 100
            assert len(ready_data["components"]) == 4
            assert len(ready_data["skill_gaps"]) == 4

            # Learning Roadmap (generate twice -> deduplicated)
            client.post(f"/api/roadmap/generate/{resume_id}/{job_id}", headers=hdr1)
            rm = client.post(f"/api/roadmap/generate/{resume_id}/{job_id}", headers=hdr1)
            assert rm.status_code == 200
            steps = rm.json()
            assert len(steps) == 2
            upd = client.put(f"/api/roadmap/step/{steps[0]['roadmap_id']}", json={"status": "completed"}, headers=hdr1)
            assert upd.status_code == 200 and upd.json()["status"] == "completed"

            # Interview Practice -> Submit Answer -> Save Results
            qs = client.post(
                "/api/interview/questions",
                json={"job_id": job_id, "resume_id": resume_id, "num_questions": 2},
                headers=hdr1,
            )
            assert qs.status_code == 200 and qs.json()["total_questions"] == 2
            first_q = qs.json()["questions"][0]
            ev = client.post(
                "/api/interview/answer",
                json={
                    "interview_id": first_q["interview_id"],
                    "job_id": job_id,
                    "question": first_q["question"],
                    "answer": "I check EXPLAIN ANALYZE and add appropriate B-tree indexes.",
                    "expected_points": first_q["expected_points"],
                },
                headers=hdr1,
            )
            # 0.40*90 + 0.35*(2.5/3*100=83.33) + 0.15*80 + 0.10*90 = 86.2
            assert ev.status_code == 200 and ev.json()["score"] == 86.2
            assert ev.json()["rubric_breakdown"]["technical_accuracy"] == 90.0
            assert len(ev.json()["concept_assessments"]) == 3

        # Logout -> Login -> Retrieve Previous Results
        lo = client.post("/api/auth/logout", headers=hdr1)
        assert lo.status_code == 200
        tok_relogin = client.post(
            "/api/auth/login",
            json={"email": "student1@example.com", "password": "secret123"},
        ).json()["access_token"]
        hdr_relogin = {"Authorization": f"Bearer {tok_relogin}"}

        history = client.get("/api/analysis/history", headers=hdr_relogin).json()
        assert len(history) == 1 and history[0]["analysis_id"] == analysis_id

        gaps_missing = client.get(f"/api/skill-gaps?analysis_id={analysis_id}&status=missing", headers=hdr_relogin).json()
        assert any(g["skill_name"] == "PostgreSQL" for g in gaps_missing)

        roadmap_saved = client.get(f"/api/roadmap?job_id={job_id}", headers=hdr_relogin).json()
        assert len(roadmap_saved) == 2 and roadmap_saved[0]["status"] == "completed"

        interview_hist = client.get("/api/interview/history?answered_only=true", headers=hdr_relogin).json()
        assert len(interview_hist) == 1 and interview_hist[0]["score"] == 86.2
        assert interview_hist[0]["rubric_breakdown"]["concept_coverage"] == 83.3

        summary = client.get("/api/progress/summary", headers=hdr_relogin).json()
        assert summary["resumes_count"] == 1
        assert summary["analyses_count"] == 1
        assert summary["roadmap_completion_percentage"] == 50.0
        assert summary["interview_questions_answered"] == 1
        assert summary["average_interview_score"] == 86.2

        # Student data ownership checks across user 2
        assert client.get(f"/api/analysis/{analysis_id}", headers=hdr2).status_code == 404
        assert client.get(f"/api/roadmap/{user1_id}", headers=hdr2).status_code == 403
        assert client.get(f"/api/interview/history/{user1_id}", headers=hdr2).status_code == 403
        assert client.get(f"/api/progress/{user1_id}/summary", headers=hdr2).status_code == 403


class TestSecurityAndAIErrorMappingStage8:
    def test_ai_provider_errors_mapped_safely(self, isolated_client):
        client, tracked = isolated_client
        _, hdr = _register_and_login(client, "sec@example.com", "Security User")
        up = client.post(
            "/api/resumes/upload",
            files={
                "file": (
                    "sec.pdf",
                    io.BytesIO(
                        _make_minimal_pdf(
                            "Jane Doe Resume. Education: B.Tech Computer Science. Skills: Python, FastAPI, SQL. Experience: Backend Developer Intern."
                        )
                    ),
                    "application/pdf",
                )
            },
            headers=hdr,
        )
        resume_id = up.json()["resume_id"]
        tracked.append((resume_id, hdr))

        for exc, code in [
            (RateLimitError("429"), 429),
            (AITimeoutError("timed out"), 504),
            (NetworkError("offline"), 503),
            (AuthenticationError("invalid AIzaSecretKey"), 503),
            (MalformedResponseError("bad json"), 502),
        ]:
            with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mf:
                mf.side_effect = exc
                resp = client.post(f"/api/analysis/resume/{resume_id}", headers=hdr)
                assert resp.status_code == code
                assert "AIzaSecretKey" not in resp.text

    def test_roadmap_retries_transient_timeout_without_duplicates(self, isolated_client):
        client, tracked = isolated_client
        _, hdr = _register_and_login(client, "rmretry@example.com", "Roadmap Retry")
        up = client.post(
            "/api/resumes/upload",
            files={
                "file": (
                    "cv.pdf",
                    io.BytesIO(
                        _make_minimal_pdf(
                            "Jane Doe Resume. Education: B.Tech Computer Science. Skills: Python, FastAPI, SQL. Experience: Backend Developer Intern."
                        )
                    ),
                    "application/pdf",
                )
            },
            headers=hdr,
        )
        resume_id = up.json()["resume_id"]
        tracked.append((resume_id, hdr))
        job_id = client.get("/api/jobs?q=Backend", headers=hdr).json()[0]["job_id"]

        calls: list[str] = []

        def flaky_roadmap(prompt: str, **kwargs) -> str:
            calls.append(prompt)
            if "roadmap_steps" in prompt and len([c for c in calls if "roadmap_steps" in c]) == 1:
                raise AITimeoutError("transient timeout")
            return _mock_ai_router(prompt, **kwargs)

        with patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.generate_text.side_effect = flaky_roadmap
            mock_factory.return_value = mock_provider

            # Run analysis first so persisted skill gaps exist
            assert client.post(f"/api/analysis/readiness/{resume_id}/{job_id}", headers=hdr).status_code == 200
            calls.clear()

            # Roadmap generation should reuse saved gaps (no resume/JD re-extraction calls), retry once on timeout, and persist cleanly
            rm = client.post(f"/api/roadmap/generate/{resume_id}/{job_id}", headers=hdr)
            assert rm.status_code == 200
            assert len(rm.json()) == 2
            assert all("roadmap_steps" in c for c in calls)
            assert len(calls) == 2

            # Calling again replaces rows cleanly without duplicates
            rm2 = client.post(f"/api/roadmap/generate/{resume_id}/{job_id}", headers=hdr)
            assert rm2.status_code == 200
            saved = client.get(f"/api/roadmap?job_id={job_id}", headers=hdr).json()
            assert len(saved) == 2

            # Truncated JSON from Groq (finish_reason=length) maps to 502 without corrupting saved rows
            mock_provider.generate_text.side_effect = None
            mock_provider.generate_text.return_value = '{"roadmap_steps": [{"skill_name": "PostgreSQL", "step_order": 1'
            bad_rm = client.post(f"/api/roadmap/generate/{resume_id}/{job_id}", headers=hdr)
            assert bad_rm.status_code == 502
            assert bad_rm.json()["detail"] == "AI service returned an invalid response. Please try again."
            assert len(client.get(f"/api/roadmap?job_id={job_id}", headers=hdr).json()) == 2

    def test_readiness_upload_with_gemini_response_structures(self, isolated_client, tmp_path, monkeypatch):
        """Exercise /api/analysis/readiness-upload through GeminiProvider with realistic Gemini SDK responses."""
        from google.genai import types
        from backend.app.ai.providers.gemini_provider import GeminiProvider

        monkeypatch.setenv("SKILLORA_UPLOAD_ROOT", str(tmp_path / "uploads"))
        client, _ = isolated_client
        _, hdr = _register_and_login(client, "gemupload@example.com", "Gemini Upload")
        job_id = client.get("/api/jobs?q=Backend", headers=hdr).json()[0]["job_id"]

        resume_payload = {
            "technical_skills": [
                {"skill_name": "Python", "evidence": "Skills: Python, FastAPI, PostgreSQL", "category": "technical"},
                {"skill_name": "FastAPI", "evidence": "Skills: Python, FastAPI, PostgreSQL", "category": "technical"},
                {"skill_name": "PostgreSQL", "evidence": "Skills: Python, FastAPI, PostgreSQL", "category": "technical"},
            ],
            "soft_skills": None,
            "tools_technologies": [{"skill_name": "Docker", "evidence": "Docker", "category": "tool"}],
            "education": [{"degree": "B.Tech Computer Science", "graduation_year": "May 2025"}],
            "work_experience": [],
            "internships": None,
            "projects": [],
            "certifications": None,
            "missing_information": None,
        }
        job_payload = {
            "job_title": "Backend Developer",
            "required_technical_skills": [
                {"skill_name": "Python", "evidence": "proficient in python or node.js", "is_required": True, "category": "technical"},
                {"skill_name": "PostgreSQL", "evidence": "sql, postgresql, and restful api design.", "is_required": True, "category": "technical"},
            ],
            "preferred_technical_skills": None,
            "soft_skills": None,
            "education_requirements": [],
            "experience_requirements": [],
            "responsibilities": [],
            "tools_technologies": [{"skill_name": "Docker", "evidence": "containerize services using docker.", "is_required": True, "category": "tool"}],
            "important_qualifications": None,
            "missing_information": None,
        }

        def fake_generate_content(*, model, contents, config):
            payload = resume_payload if "RESUME TEXT:" in contents else job_payload
            return types.GenerateContentResponse(
                candidates=[
                    types.Candidate(
                        finish_reason=types.FinishReason.STOP,
                        content=types.Content(
                            role="model",
                            parts=[
                                types.Part(text="Thinking through extraction...", thought=True),
                                types.Part(text=json.dumps(payload)),
                            ],
                        ),
                    )
                ]
            )

        with patch("backend.app.ai.providers.gemini_provider.genai.Client") as mock_genai_cls, \
             patch("backend.app.ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
            mock_client = MagicMock()
            mock_client.models.generate_content.side_effect = fake_generate_content
            mock_genai_cls.return_value = mock_client
            mock_factory.return_value = GeminiProvider(api_key="test-key", model="gemini-3.8-flash")

            pdf = _make_minimal_pdf(
                "Jane Doe. Education: B.Tech Computer Science 2025. Skills: Python, FastAPI, PostgreSQL, Docker. Experience: Backend Developer."
            )
            resp = client.post(
                "/api/analysis/readiness-upload",
                data={"job_id": str(job_id)},
                files={"file": ("resume.pdf", io.BytesIO(pdf), "application/pdf")},
                headers=hdr,
            )
            assert resp.status_code == 200, resp.text
            assert resp.json()["match_score"] >= 0

            # Now simulate Gemini exhausting max_output_tokens on thought parts (200 OK with empty text)
            mock_client.models.generate_content.side_effect = None
            mock_client.models.generate_content.return_value = types.GenerateContentResponse(
                candidates=[
                    types.Candidate(
                        finish_reason=types.FinishReason.MAX_TOKENS,
                        content=types.Content(
                            role="model",
                            parts=[types.Part(text="Thinking...", thought=True)],
                        ),
                    )
                ]
            )
            bad_resp = client.post(
                "/api/analysis/readiness-upload",
                data={"job_id": str(job_id)},
                files={"file": ("resume.pdf", io.BytesIO(pdf), "application/pdf")},
                headers=hdr,
            )
            assert bad_resp.status_code == 502
            assert bad_resp.json()["detail"] == "AI service returned an invalid response. Please try again."

    def test_resume_analysis_workflow_uses_groq_120b_for_both_calls_and_roadmap_uses_20b(
        self, isolated_client, tmp_path, monkeypatch
    ):
        """Regression test: readiness-upload makes BOTH resume & job calls via Groq 120b (never Gemini), and roadmap uses Groq 20b."""
        from backend.app.ai.config import ai_settings

        monkeypatch.setenv("SKILLORA_UPLOAD_ROOT", str(tmp_path / "uploads"))
        client, _ = isolated_client
        _, hdr = _register_and_login(client, "groqflow@example.com", "Groq Workflow")
        job_id = client.get("/api/jobs?q=Backend", headers=hdr).json()[0]["job_id"]

        resume_payload = {
            "technical_skills": [
                {"skill_name": "Python", "evidence": "Python, FastAPI", "category": "technical"},
            ],
            "soft_skills": [],
            "tools_technologies": [
                {"skill_name": "Docker", "evidence": "Docker", "category": "tool"},
            ],
            "education": [{"degree": "B.Tech Computer Science", "graduation_year": 2025}],
            "work_experience": [],
            "internships": [],
            "projects": [],
            "certifications": [],
            "missing_information": [],
        }
        job_payload = {
            "job_title": "Backend Developer",
            "required_technical_skills": [
                {"skill_name": "Python", "evidence": "proficient in python or node.js", "is_required": True, "category": "technical"},
                {"skill_name": "PostgreSQL", "evidence": "sql, postgresql, and restful api design.", "is_required": True, "category": "technical"},
            ],
            "preferred_technical_skills": [],
            "soft_skills": [],
            "education_requirements": [],
            "experience_requirements": [],
            "responsibilities": [],
            "tools_technologies": [
                {"skill_name": "Docker", "evidence": "containerize services using docker.", "is_required": True, "category": "tool"},
            ],
            "important_qualifications": [],
            "missing_information": [],
        }
        roadmap_payload = {
            "roadmap_steps": [
                {
                    "skill_name": "PostgreSQL",
                    "step_order": 1,
                    "learning_objective": "Learn SQL indexing and query optimization",
                    "estimated_duration_hours": 4.0,
                    "resources": [
                        {
                            "title": "PostgreSQL Docs",
                            "url": "https://www.postgresql.org/docs/",
                            "resource_type": "documentation",
                            "is_free": True,
                        }
                    ],
                    "status": "pending",
                    "prerequisites": [],
                }
            ]
        }

        recorded_calls: list[dict] = []

        def fake_groq_create(**kwargs):
            recorded_calls.append(kwargs)
            user_prompt = kwargs["messages"][-1]["content"]
            if "RESUME TEXT:" in user_prompt:
                content = json.dumps(resume_payload)
            elif "roadmap_steps" in user_prompt:
                content = json.dumps(roadmap_payload)
            else:
                content = json.dumps(job_payload)
            choice = MagicMock()
            choice.finish_reason = "stop"
            choice.message.content = content
            return MagicMock(choices=[choice])

        pdf = _make_minimal_pdf(
            "Jane Doe. Education: B.Tech Computer Science 2025. Skills: Python, FastAPI, Docker. Experience: Backend Developer."
        )

        with patch("backend.app.ai.providers.factory.GeminiProvider") as mock_gemini_cls, \
             patch("backend.app.ai.providers.groq_provider.Groq") as mock_groq_cls, \
             patch.object(ai_settings, "ai_provider", "gemini"), \
             patch.object(ai_settings, "gemini_api_key", ""), \
             patch.object(ai_settings, "groq_api_key", "test-groq-key"):
            mock_client = MagicMock()
            mock_client.chat.completions.create.side_effect = fake_groq_create
            mock_groq_cls.return_value = mock_client

            # 1. Full Resume Analysis workflow (resume extraction + job analysis)
            resp = client.post(
                "/api/analysis/readiness-upload",
                data={"job_id": str(job_id)},
                files={"file": ("resume.pdf", io.BytesIO(pdf), "application/pdf")},
                headers=hdr,
            )
            assert resp.status_code == 200, resp.text
            assert len(recorded_calls) == 2
            assert [c["model"] for c in recorded_calls] == [
                "openai/gpt-oss-120b",
                "openai/gpt-oss-120b",
            ]
            mock_gemini_cls.assert_not_called()

            # 2. Roadmap Generation continues to use openai/gpt-oss-20b
            resume_id = resp.json()["resume_id"]
            rm_resp = client.post(f"/api/roadmap/generate/{resume_id}/{job_id}", headers=hdr)
            assert rm_resp.status_code == 200, rm_resp.text
            assert len(recorded_calls) == 3
            assert recorded_calls[2]["model"] == "openai/gpt-oss-20b"
            mock_gemini_cls.assert_not_called()

            # 3. Interview routing still respects ai_settings.ai_provider (untouched)
            from backend.app.ai.providers.factory import ProviderFactory
            ProviderFactory.get_provider()
            mock_gemini_cls.assert_called_once()

    def test_interview_endpoints_use_groq_120b_without_gemini_and_map_errors(
        self, isolated_client
    ):
        """Interview questions and answer evaluation endpoints route through Groq 120b without Gemini and map errors safely."""
        from backend.app.ai.config import ai_settings

        client, _ = isolated_client
        _, hdr = _register_and_login(client, "intgroq@example.com", "Interview Groq")
        job_id = client.get("/api/jobs?q=Backend", headers=hdr).json()[0]["job_id"]

        questions_payload = {
            "questions": [
                {
                    "question_id": 1,
                    "question": "How do you optimize slow PostgreSQL queries?",
                    "category": "Technical",
                    "difficulty": "Medium",
                    "expected_answer_points": ["EXPLAIN ANALYZE", "Indexes"],
                    "skill_tags": ["PostgreSQL"],
                    "follow_up_hints": ["Index selectivity"],
                }
            ]
        }
        eval_payload = {
            "rubric": {
                "technical_accuracy": 90.0,
                "concept_coverage": 100.0,
                "depth_and_tradeoffs": 80.0,
                "clarity_and_structure": 90.0,
            },
            "concept_assessments": [
                {"concept": "EXPLAIN ANALYZE", "status": "covered", "evidence": "Mentioned EXPLAIN ANALYZE"},
                {"concept": "Indexes", "status": "covered", "evidence": "Mentioned indexes"},
            ],
            "score": 92.0,
            "feedback": "Clear explanation.",
            "strengths": ["Practical SQL tuning"],
            "missing_concepts": [],
            "improvement_suggestions": ["Mention composite index order"],
        }

        job_payload = {
            "job_title": "Backend Developer",
            "required_technical_skills": [
                {"skill_name": "Python", "evidence": "proficient in python or node.js", "is_required": True, "category": "technical"},
            ],
            "preferred_technical_skills": [],
            "soft_skills": [],
            "education_requirements": [],
            "experience_requirements": [],
            "responsibilities": [],
            "tools_technologies": [],
            "important_qualifications": [],
            "missing_information": [],
        }

        recorded_models: list[str] = []

        def fake_groq_create(**kwargs):
            recorded_models.append(kwargs["model"])
            user_prompt = kwargs["messages"][-1]["content"]
            if "JOB DESCRIPTION TEXT:" in user_prompt:
                content = json.dumps(job_payload)
            elif "interview questions" in user_prompt:
                content = json.dumps(questions_payload)
            else:
                content = json.dumps(eval_payload)
            choice = MagicMock()
            choice.finish_reason = "stop"
            choice.message.content = content
            return MagicMock(choices=[choice])

        with patch("backend.app.ai.providers.factory.GeminiProvider") as mock_gemini_cls, \
             patch("backend.app.ai.providers.groq_provider.Groq") as mock_groq_cls, \
             patch.object(ai_settings, "ai_provider", "gemini"), \
             patch.object(ai_settings, "gemini_api_key", ""), \
             patch.object(ai_settings, "groq_api_key", "test-groq-key"):
            mock_client = MagicMock()
            mock_client.chat.completions.create.side_effect = fake_groq_create
            mock_groq_cls.return_value = mock_client

            q_resp = client.post(
                "/api/interview/questions",
                json={"job_id": job_id, "num_questions": 1},
                headers=hdr,
            )
            assert q_resp.status_code == 200, q_resp.text
            first_q = q_resp.json()["questions"][0]

            a_resp = client.post(
                "/api/interview/answer",
                json={
                    "interview_id": first_q["interview_id"],
                    "job_id": job_id,
                    "question": first_q["question"],
                    "answer": "I run EXPLAIN ANALYZE and add B-tree indexes.",
                    "expected_points": first_q["expected_points"],
                },
                headers=hdr,
            )
            assert a_resp.status_code == 200, a_resp.text
            assert a_resp.json()["score"] == 92.0
            assert recorded_models == ["openai/gpt-oss-120b", "openai/gpt-oss-120b", "openai/gpt-oss-120b"]
            mock_gemini_cls.assert_not_called()

            # Error mappings through endpoints: RateLimitError -> 429, TimeoutError -> 504, MalformedResponseError -> 502
            import httpx
            from groq import APITimeoutError, RateLimitError as GroqRateLimitError

            http_req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
            mock_client.chat.completions.create.side_effect = GroqRateLimitError(
                "rate limit", response=httpx.Response(429, request=http_req), body=None
            )
            assert client.post("/api/interview/questions", json={"job_id": job_id, "num_questions": 1}, headers=hdr).status_code == 429

            mock_client.chat.completions.create.side_effect = APITimeoutError(request=http_req)
            assert client.post(
                "/api/interview/answer",
                json={"interview_id": first_q["interview_id"], "job_id": job_id, "question": first_q["question"], "answer": "Test"},
                headers=hdr,
            ).status_code == 504

            mock_client.chat.completions.create.side_effect = None
            bad_choice = MagicMock()
            bad_choice.finish_reason = "length"
            bad_choice.message.content = '{"score": 5'
            mock_client.chat.completions.create.return_value = MagicMock(choices=[bad_choice])
            assert client.post(
                "/api/interview/answer",
                json={"interview_id": first_q["interview_id"], "job_id": job_id, "question": first_q["question"], "answer": "Test"},
                headers=hdr,
            ).status_code == 502
            mock_gemini_cls.assert_not_called()
