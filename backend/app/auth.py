from datetime import datetime, timedelta, timezone
from pathlib import Path
import logging
import os
import secrets
from typing import Optional

from dotenv import load_dotenv
from jose import JWTError, jwt
from passlib.context import CryptContext

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
for _env_path in (_PROJECT_ROOT / "backend" / ".env", _PROJECT_ROOT / ".env"):
    if _env_path.is_file():
        load_dotenv(_env_path)

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

_INSECURE_SECRET_PLACEHOLDERS = {
    "your-super-secret-key-change-in-production",
    "change-me",
    "secret",
}


def is_production_environment() -> bool:
    """Return True when running in a deployed/production environment."""
    if (os.getenv("VERCEL") or "").strip().lower() in {"1", "true", "yes"}:
        return True
    if (os.getenv("VERCEL_ENV") or "").strip().lower() in {"production", "preview"}:
        return True
    for var in ("ENVIRONMENT", "APP_ENV", "SKILLORA_ENV"):
        if (os.getenv(var) or "").strip().lower() in {"production", "prod"}:
            return True
    return False


def resolve_secret_key() -> str:
    """Resolve JWT signing secret, failing fast in production if missing or weak."""
    raw = (os.getenv("SECRET_KEY") or "").strip().strip('"').strip("'")
    in_prod = is_production_environment()
    if not raw or raw.lower() in _INSECURE_SECRET_PLACEHOLDERS:
        if in_prod:
            raise RuntimeError(
                "SECRET_KEY environment variable must be set to a strong non-default secret in production."
            )
        logger.warning("SECRET_KEY missing or placeholder in non-production; using ephemeral dev key.")
        return secrets.token_urlsafe(32)
    if in_prod and len(raw) < 32:
        raise RuntimeError(
            "SECRET_KEY must be at least 32 characters in production."
        )
    return raw


# JWT settings
SECRET_KEY = resolve_secret_key()
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
MAX_BCRYPT_BYTES = 72


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not plain_password or not hashed_password:
        return False
    if len(plain_password.encode("utf-8")) > MAX_BCRYPT_BYTES:
        return False
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except (ValueError, TypeError):
        return False


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[dict]:
    if not token or not isinstance(token, str):
        return None
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require_exp": True, "require_sub": True},
        )
        sub = payload.get("sub")
        if not isinstance(sub, str) or not sub.strip():
            return None
        return payload
    except JWTError:
        return None
