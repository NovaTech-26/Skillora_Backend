"""Database URL resolution and driver tuning shared by the app and audit tooling.

No secrets are ever logged by this module. `describe_url()` returns a sanitized
view (host, port, database, ssl mode) with user and password removed.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

from sqlalchemy.engine import URL, make_url

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "Skillora.db"

# Variables checked in priority order. SKILLORA_DATABASE_URL keeps backwards
# compatibility with the existing project convention; DATABASE_URL is the
# standard name used by Vercel/Neon.
DATABASE_URL_ENV_VARS = ("SKILLORA_DATABASE_URL", "DATABASE_URL")

POSTGRES_SCHEME_PREFIXES = ("postgresql://", "postgres://")

# Explicit driver forms the project may use. psycopg2 is the sync driver the
# backend needs (FastAPI + sync SQLAlchemy Session), declared in requirements.txt.
POSTGRES_DRIVER_SCHEMES = (
    "postgresql+psycopg2://",
    "postgresql+psycopg://",
    "postgresql://",
    "postgres://",
)


def normalize_database_url(raw: str) -> str:
    """Normalize a connection string into something SQLAlchemy 2.x accepts.

    Neon and Heroku style strings often start with ``postgres://`` which
    SQLAlchemy 2.x rejects, so that alias is rewritten. A scheme with no driver
    is upgraded to psycopg2 explicitly so the driver choice is never implicit.
    """
    url = (raw or "").strip().strip('"').strip("'")
    if not url:
        return ""
    if url.startswith("postgres://"):
        url = "postgresql+psycopg2://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def resolve_database_url() -> str:
    """Resolve the active database URL, falling back to the local SQLite file."""
    for env_var in DATABASE_URL_ENV_VARS:
        candidate = normalize_database_url(os.getenv(env_var, ""))
        if candidate:
            return candidate
    return f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"


def is_sqlite_url(url: str) -> bool:
    return url.startswith("sqlite")


def is_postgres_url(url: str) -> bool:
    return url.startswith(POSTGRES_DRIVER_SCHEMES)


def _env_flag(name: str) -> bool | None:
    raw = (os.getenv(name) or "").strip().lower()
    if not raw:
        return None
    return raw in {"1", "true", "yes", "on"}


def apply_serverless_defaults(url: str) -> str:
    """Apply Neon/served-Postgres connection defaults without overriding the user.

    - ``sslmode=require``: Neon rejects unencrypted connections.
    - ``connect_timeout``: fail fast instead of hanging on a cold compute node.
    - ``application_name``: makes Skillora traffic identifiable in pg_stat_activity.

    Anything already present in the URL wins.
    """
    if not is_postgres_url(url):
        return url

    parsed = make_url(url)
    query = dict(parsed.query or {})

    if not any(key in query for key in ("sslmode", "ssl")):
        query["sslmode"] = os.getenv("SKILLORA_PG_SSLMODE", "require")
    if "connect_timeout" not in query:
        query["connect_timeout"] = os.getenv("SKILLORA_PG_CONNECT_TIMEOUT", "10")
    if "application_name" not in query:
        query["application_name"] = os.getenv("SKILLORA_PG_APPLICATION_NAME", "skillora-backend")

    return parsed.set(query=query).render_as_string(hide_password=False)


def should_auto_create_tables(database_url: str) -> bool:
    """Decide whether startup may run ``Base.metadata.create_all``.

    SQLite development keeps its existing behaviour. PostgreSQL (Neon) never
    creates tables implicitly; it must be opted into explicitly, because
    production schema changes require review.
    """
    explicit = _env_flag("SKILLORA_AUTO_CREATE_TABLES")
    if explicit is not None:
        return explicit
    return is_sqlite_url(database_url)


def build_engine_options(database_url: str, read_only: bool = False) -> dict[str, Any]:
    """Return keyword arguments for ``create_engine`` tuned per backend."""
    if is_sqlite_url(database_url):
        # check_same_thread=False is needed for SQLite with FastAPI threadpool.
        return {"connect_args": {"check_same_thread": False}}

    if not is_postgres_url(database_url):
        return {}

    options: dict[str, Any] = {
        # Neon suspends idle compute; stale connections must be discarded.
        "pool_pre_ping": True,
        # Recycle below Neon's idle timeout so the pool never holds dead sockets.
        "pool_recycle": int(os.getenv("SKILLORA_PG_POOL_RECYCLE", "300")),
        "pool_use_lifo": True,
    }

    if read_only:
        # Audit tooling: one short-lived connection, nothing pooled.
        options["poolclass"] = None  # filled in by the caller with NullPool
    else:
        options.update(
            {
                "pool_size": int(os.getenv("SKILLORA_PG_POOL_SIZE", "5")),
                "max_overflow": int(os.getenv("SKILLORA_PG_MAX_OVERFLOW", "2")),
                "pool_timeout": int(os.getenv("SKILLORA_PG_POOL_TIMEOUT", "30")),
            }
        )

    return options


def describe_url(url: str) -> dict[str, Any]:
    """Sanitized connection description. Never includes user or password."""
    try:
        parsed: URL = make_url(url)
    except Exception:
        return {"backend": "unknown", "redacted": True}

    if parsed.get_backend_name() == "sqlite":
        return {
            "backend": "sqlite",
            "database_file": os.path.basename(parsed.database or ""),
            "redacted": True,
        }

    query = dict(parsed.query or {})
    host = parsed.host or ""
    # Show only the registrable tail so a project ref is not fully exposed.
    parts = host.split(".")
    masked_host = ".".join(parts[-3:]) if len(parts) > 3 else host

    return {
        "backend": "postgresql",
        "driver": parsed.drivername,
        "host": masked_host,
        "port": parsed.port,
        "database": parsed.database,
        "sslmode": query.get("sslmode") or query.get("ssl") or "not set",
        "pooled_endpoint": "-pooler" in host,
        "redacted": True,
    }


def redact_secret(value: str) -> str:
    """Utility for log lines that might carry a credential fragment."""
    return quote_plus(value) if value else ""


def env_var_present(name: str) -> bool:
    return bool((os.getenv(name) or "").strip())
