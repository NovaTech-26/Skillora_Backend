import os
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv
from .database_base import Base

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
for _env_path in (_PROJECT_ROOT / "backend" / ".env", _PROJECT_ROOT / ".env"):
    if _env_path.is_file():
        load_dotenv(_env_path)

# Keep the default database anchored to this module, not the process CWD.
# The repository's existing populated database is at the project root.
_DEFAULT_DATABASE_PATH = _PROJECT_ROOT / "Skillora.db"
SQLALCHEMY_DATABASE_URL = (
    os.getenv("SKILLORA_DATABASE_URL")
    or os.getenv("DATABASE_URL")
    or f"sqlite:///{_DEFAULT_DATABASE_PATH.as_posix()}"
)

# check_same_thread=False is needed for SQLite.
_engine_options = (
    {"connect_args": {"check_same_thread": False}}
    if SQLALCHEMY_DATABASE_URL.startswith("sqlite")
    else {}
)
engine = create_engine(SQLALCHEMY_DATABASE_URL, **_engine_options)

if SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
