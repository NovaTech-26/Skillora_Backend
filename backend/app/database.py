import os
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from .database_base import Base

# Keep the default database anchored to this module, not the process CWD.
# The repository's existing populated database is at the project root.
_DEFAULT_DATABASE_PATH = Path(__file__).resolve().parents[2] / "Skillora.db"
SQLALCHEMY_DATABASE_URL = os.getenv(
    "SKILLORA_DATABASE_URL", f"sqlite:///{_DEFAULT_DATABASE_PATH.as_posix()}"
)

# check_same_thread=False is needed for SQLite.
_engine_options = (
    {"connect_args": {"check_same_thread": False}}
    if SQLALCHEMY_DATABASE_URL.startswith("sqlite")
    else {}
)
engine = create_engine(SQLALCHEMY_DATABASE_URL, **_engine_options)

# Enable foreign key enforcement for SQLite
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
