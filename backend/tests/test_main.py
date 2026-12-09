import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database import get_db, SessionLocal
from backend.app import models

client = TestClient(app)

def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_user_registration_and_login():
    email = "teststudent@example.com"
    password = "securepassword123"

    # Clean up if already exists from prior run (using raw SQL delete or cascading correctly)
    db = SessionLocal()
    existing = db.query(models.User).filter(models.User.email == email).first()
    if existing:
        # Delete related profiles first if needed or let cascade handle it, but since CASCADE is in DB:
        db.execute(models.StudentProfile.__table__.delete().where(models.StudentProfile.user_id == existing.user_id))
        db.execute(models.Resume.__table__.delete().where(models.Resume.user_id == existing.user_id))
        db.delete(existing)
        db.commit()
    db.close()

    # Register
    response = client.post("/api/auth/register", json={
        "email": email,
        "full_name": "Test Student",
        "password": password
    })
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == email
    assert "user_id" in data
    user_id = data["user_id"]

    # Login - now uses /api/auth/token endpoint
    login_res = client.post("/api/auth/token", json={
        "email": email,
        "full_name": "Test Student",
        "password": password
    })
    assert login_res.status_code == 200
    assert "access_token" in login_res.json()
    assert login_res.json()["token_type"] == "bearer"
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Unauthenticated profile request is rejected
    unauth_res = client.get(f"/api/profile/{user_id}")
    assert unauth_res.status_code == 401

    # Get Profile
    profile_res = client.get(f"/api/profile/{user_id}", headers=headers)
    assert profile_res.status_code == 200
    assert profile_res.json()["user_id"] == user_id

    # Update Profile
    update_res = client.put(f"/api/profile/{user_id}", json={
        "college": "MIT",
        "degree": "B.Tech",
        "branch": "Computer Science",
        "graduation_year": 2027,
        "skills": "Python, FastAPI, React"
    }, headers=headers)
    assert update_res.status_code == 200
    assert update_res.json()["college"] == "MIT"
    assert update_res.json()["skills"] == "Python, FastAPI, React"