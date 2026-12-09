import pytest
from fastapi.testclient import TestClient
import io
from backend.app.main import app
from backend.app.database import SessionLocal
from backend.app import models

client = TestClient(app)

# Fixtures
@pytest.fixture
def test_user():
    """Create a test user and return token"""
    email = "resumetest@example.com"
    password = "testpassword123"

    db = SessionLocal()
    existing = db.query(models.User).filter(models.User.email == email).first()
    if existing:
        db.execute(models.StudentProfile.__table__.delete().where(models.StudentProfile.user_id == existing.user_id))
        db.execute(models.Resume.__table__.delete().where(models.Resume.user_id == existing.user_id))
        db.delete(existing)
        db.commit()
    db.close()

    # Register
    reg = client.post("/api/auth/register", json={
        "email": email,
        "full_name": "Resume Test User",
        "password": password
    })
    assert reg.status_code == 201
    user_id = reg.json()["user_id"]

    # Login to get token
    login = client.post("/api/auth/token", json={
        "email": email,
        "full_name": "Resume Test User",
        "password": password
    })
    assert login.status_code == 200
    token = login.json()["access_token"]

    return {"token": token, "user_id": user_id}

@pytest.fixture
def auth_headers(test_user):
    return {"Authorization": f"Bearer {test_user['token']}"}

# PDF test file (minimal valid PDF)
PDF_CONTENT = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \ntrailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n193\n%%EOF"

# DOCX test file (minimal valid DOCX - actually a zip)
DOCX_CONTENT = b"PK\x03\x04\x14\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"

# Invalid file content
TXT_CONTENT = b"This is a text file, not a resume."

class TestResumeUpload:
    def test_upload_valid_pdf(self, auth_headers):
        files = {"file": ("test_resume.pdf", io.BytesIO(PDF_CONTENT), "application/pdf")}
        response = client.post("/api/resumes/upload", files=files, headers=auth_headers)
        assert response.status_code == 201
        data = response.json()
        assert data["file_name"] == "test_resume.pdf"
        assert data["file_type"] == "pdf"
        assert "resume_id" in data
        assert "uploaded_at" in data

    def test_upload_valid_docx(self, auth_headers):
        files = {"file": ("resume.docx", io.BytesIO(DOCX_CONTENT), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
        response = client.post("/api/resumes/upload", files=files, headers=auth_headers)
        assert response.status_code == 201
        data = response.json()
        assert data["file_name"] == "resume.docx"
        assert data["file_type"] == "docx"

    def test_upload_invalid_extension_txt(self, auth_headers):
        files = {"file": ("resume.txt", io.BytesIO(TXT_CONTENT), "text/plain")}
        response = client.post("/api/resumes/upload", files=files, headers=auth_headers)
        assert response.status_code == 400
        assert "Invalid file type" in response.json()["detail"]

    def test_upload_invalid_mime_type(self, auth_headers):
        # PDF extension but wrong MIME
        files = {"file": ("fake.pdf", io.BytesIO(TXT_CONTENT), "text/plain")}
        response = client.post("/api/resumes/upload", files=files, headers=auth_headers)
        assert response.status_code == 400

    def test_upload_empty_file(self, auth_headers):
        files = {"file": ("empty.pdf", io.BytesIO(b""), "application/pdf")}
        response = client.post("/api/resumes/upload", files=files, headers=auth_headers)
        assert response.status_code == 400
        assert "empty" in response.json()["detail"].lower()

    def test_upload_exact_size_limit(self, auth_headers):
        # Exactly 2.5 MB (2,621,440 bytes) must succeed
        pad_len = 2_621_440 - len(PDF_CONTENT)
        exact_content = PDF_CONTENT + (b" " * pad_len)
        assert len(exact_content) == 2_621_440
        files = {"file": ("exact.pdf", io.BytesIO(exact_content), "application/pdf")}
        response = client.post("/api/resumes/upload", files=files, headers=auth_headers)
        assert response.status_code == 201
        assert response.json()["file_name"] == "exact.pdf"

    def test_upload_exceeds_size_limit(self, auth_headers):
        # Create file > 2.5 MB (2,621,441 bytes)
        large_content = b"%PDF-1.4\n" + (b"x" * (2_621_441 - 9))
        assert len(large_content) == 2_621_441
        files = {"file": ("large.pdf", io.BytesIO(large_content), "application/pdf")}
        response = client.post("/api/resumes/upload", files=files, headers=auth_headers)
        assert response.status_code == 413
        assert response.json()["detail"] == "Maximum resume file size is 2.5 MB."

    def test_upload_unauthorized(self):
        files = {"file": ("test.pdf", io.BytesIO(PDF_CONTENT), "application/pdf")}
        response = client.post("/api/resumes/upload", files=files)
        assert response.status_code == 401

class TestResumeList:
    def test_list_resumes_empty(self, auth_headers):
        response = client.get("/api/resumes", headers=auth_headers)
        assert response.status_code == 200
        assert response.json() == []

    def test_list_resumes_after_upload(self, auth_headers):
        # Upload two resumes
        files1 = {"file": ("resume1.pdf", io.BytesIO(PDF_CONTENT), "application/pdf")}
        files2 = {"file": ("resume2.pdf", io.BytesIO(PDF_CONTENT), "application/pdf")}
        client.post("/api/resumes/upload", files=files1, headers=auth_headers)
        client.post("/api/resumes/upload", files=files2, headers=auth_headers)

        response = client.get("/api/resumes", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["file_name"] in ["resume1.pdf", "resume2.pdf"]

    def test_list_unauthorized(self):
        response = client.get("/api/resumes")
        assert response.status_code == 401

class TestResumeGet:
    def test_get_resume_success(self, auth_headers):
        files = {"file": ("my_resume.pdf", io.BytesIO(PDF_CONTENT), "application/pdf")}
        upload_res = client.post("/api/resumes/upload", files=files, headers=auth_headers)
        resume_id = upload_res.json()["resume_id"]

        response = client.get(f"/api/resumes/{resume_id}", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["resume_id"] == resume_id
        assert data["file_name"] == "my_resume.pdf"

    def test_get_resume_not_found(self, auth_headers):
        response = client.get("/api/resumes/99999", headers=auth_headers)
        assert response.status_code == 404

    def test_get_resume_cross_user_access_denied(self, auth_headers):
        # Upload as user1
        files = {"file": ("user1.pdf", io.BytesIO(PDF_CONTENT), "application/pdf")}
        upload_res = client.post("/api/resumes/upload", files=files, headers=auth_headers)
        resume_id = upload_res.json()["resume_id"]

        # Create user2
        email2 = "user2@example.com"
        password2 = "password123"
        client.post("/api/auth/register", json={"email": email2, "full_name": "User2", "password": password2})
        login2 = client.post("/api/auth/token", json={"email": email2, "full_name": "User2", "password": password2})
        token2 = login2.json()["access_token"]
        headers2 = {"Authorization": f"Bearer {token2}"}

        # User2 tries to access user1's resume
        response = client.get(f"/api/resumes/{resume_id}", headers=headers2)
        assert response.status_code == 404  # Should not find (ownership check)

    def test_get_unauthorized(self):
        response = client.get("/api/resumes/1")
        assert response.status_code == 401

class TestResumeDelete:
    def test_delete_resume_success(self, auth_headers):
        files = {"file": ("to_delete.pdf", io.BytesIO(PDF_CONTENT), "application/pdf")}
        upload_res = client.post("/api/resumes/upload", files=files, headers=auth_headers)
        resume_id = upload_res.json()["resume_id"]

        response = client.delete(f"/api/resumes/{resume_id}", headers=auth_headers)
        assert response.status_code == 204

        # Verify deleted
        get_res = client.get(f"/api/resumes/{resume_id}", headers=auth_headers)
        assert get_res.status_code == 404

    def test_delete_resume_not_found(self, auth_headers):
        response = client.delete("/api/resumes/99999", headers=auth_headers)
        assert response.status_code == 404

    def test_delete_cross_user_denied(self, auth_headers):
        files = {"file": ("user1_del.pdf", io.BytesIO(PDF_CONTENT), "application/pdf")}
        upload_res = client.post("/api/resumes/upload", files=files, headers=auth_headers)
        resume_id = upload_res.json()["resume_id"]

        # Create user2
        email2 = "user2del@example.com"
        password2 = "password123"
        client.post("/api/auth/register", json={"email": email2, "full_name": "User2", "password": password2})
        login2 = client.post("/api/auth/token", json={"email": email2, "full_name": "User2", "password": password2})
        token2 = login2.json()["access_token"]
        headers2 = {"Authorization": f"Bearer {token2}"}

        response = client.delete(f"/api/resumes/{resume_id}", headers=headers2)
        assert response.status_code == 404

    def test_delete_unauthorized(self):
        response = client.delete("/api/resumes/1")
        assert response.status_code == 401