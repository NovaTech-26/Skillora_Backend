import os
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv
from .database_base import Base
from .db_config import (
    PROJECT_ROOT,
    apply_serverless_defaults,
    build_engine_options,
    is_postgres_url,
    is_sqlite_url,
    resolve_database_url,
    should_auto_create_tables,
)

for _env_path in (PROJECT_ROOT / "backend" / ".env", PROJECT_ROOT / ".env"):
    if _env_path.is_file():
        load_dotenv(_env_path)

# Keep the default database anchored to this module, not the process CWD.
# The repository's existing populated database is at the project root.
# Resolution order: SKILLORA_DATABASE_URL, DATABASE_URL, then local SQLite.
SQLALCHEMY_DATABASE_URL = apply_serverless_defaults(resolve_database_url())

# Guard used by the FastAPI lifespan. PostgreSQL (Neon) never creates tables
# implicitly; set SKILLORA_AUTO_CREATE_TABLES=true to opt in explicitly.
SHOULD_AUTO_CREATE_TABLES = should_auto_create_tables(resolve_database_url())

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    **build_engine_options(SQLALCHEMY_DATABASE_URL),
)

if is_sqlite_url(SQLALCHEMY_DATABASE_URL):
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

elif is_postgres_url(SQLALCHEMY_DATABASE_URL):
    @event.listens_for(engine, "connect")
    def set_postgres_session_defaults(dbapi_connection, connection_record):
        # Keep every pooled connection inside a sane, bounded statement window
        # and make the application name visible in Neon's monitoring.
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("SET statement_timeout = '30000ms'")
            cursor.execute("SET idle_in_transaction_session_timeout = '30000ms'")
        finally:
            cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
