"""Phase 4 production security hardening verification tests (isolated SQLite, no Neon)."""

from datetime import timedelta
import io
import pytest
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app import auth
from backend.app.database import get_db
from backend.app.database_base import Base
from backend.app.main import app, resolve_cors_origins
from backend.app.services.file_service import ResumeExtractionError, resolve_safe_upload_path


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
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_secret_key_production_enforcement(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        auth.resolve_secret_key()

    monkeypatch.setenv("SECRET_KEY", "your-super-secret-key-change-in-production")
    with pytest.raises(RuntimeError):
        auth.resolve_secret_key()

    monkeypatch.setenv("SECRET_KEY", "short-key")
    with pytest.raises(RuntimeError):
        auth.resolve_secret_key()

    strong = "a" * 48
    monkeypatch.setenv("SECRET_KEY", strong)
    assert auth.resolve_secret_key() == strong


def test_secret_key_dev_uses_ephemeral_instead_of_hardcoded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.delenv("VERCEL_ENV", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("SKILLORA_ENV", raising=False)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    k1 = auth.resolve_secret_key()
    assert len(k1) >= 32
    assert k1 != "your-super-secret-key-change-in-production"


def test_jwt_validation_rejects_expired_tampered_and_missing_claims() -> None:
    expired = auth.create_access_token({"sub": "user@example.com"}, expires_delta=timedelta(minutes=-1))
    assert auth.decode_access_token(expired) is None

    no_exp = jwt.encode({"sub": "user@example.com"}, auth.SECRET_KEY, algorithm=auth.ALGORITHM)
    assert auth.decode_access_token(no_exp) is None

    no_sub = auth.create_access_token({"role": "student"})
    assert auth.decode_access_token(no_sub) is None

    valid = auth.create_access_token({"sub": "user@example.com"})
    assert auth.decode_access_token(valid + "tamper") is None
    assert auth.decode_access_token(valid)["sub"] == "user@example.com"


def test_login_with_overlong_password_returns_401_not_500(isolated_client: TestClient) -> None:
    reg = isolated_client.post(
        "/api/auth/register",
        json={"email": "sec-pw@example.com", "full_name": "Sec Pw", "password": "password123"},
    )
    assert reg.status_code == 201

    resp = isolated_client.post(
        "/api/auth/login",
        json={"email": "sec-pw@example.com", "password": "x" * 100},
    )
    assert resp.status_code == 401


def test_cors_origins_rejects_wildcard_and_restricts_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("CORS_ORIGINS", "*, https://skillora.vercel.app/, http://bad")
    monkeypatch.setenv("APP_URL", "MY_APP_URL")
    origins = resolve_cors_origins()
    assert origins == ["https://skillora.vercel.app"]

    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    monkeypatch.delenv("FRONTEND_URL", raising=False)
    monkeypatch.delenv("APP_URL", raising=False)
    assert resolve_cors_origins() == []


def test_path_traversal_filename_sanitized_and_rejected(isolated_client: TestClient, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SKILLORA_UPLOAD_ROOT", str(tmp_path / "uploads"))
    isolated_client.post(
        "/api/auth/register",
        json={"email": "trav@example.com", "full_name": "Trav User", "password": "password123"},
    )
    tok = isolated_client.post(
        "/api/auth/login",
        json={"email": "trav@example.com", "password": "password123"},
    ).json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    pdf = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
    up = isolated_client.post(
        "/api/resumes/upload",
        files={"file": ("../../evil.pdf", io.BytesIO(pdf), "application/pdf")},
        headers=hdr,
    )
    assert up.status_code == 201
    assert up.json()["file_name"] == "evil.pdf"

    with pytest.raises(ResumeExtractionError):
        resolve_safe_upload_path("../../etc/passwd")
