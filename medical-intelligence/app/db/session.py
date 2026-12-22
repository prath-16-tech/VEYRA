"""Database engine and session helpers (PostgreSQL in production, SQLite for standalone/tests)."""

from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.db.base import Base


def create_db_engine(database_url: str | None = None):
    url = database_url or get_settings().DATABASE_URL
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True, future=True)


def create_session_factory(database_url: str | None = None):
    engine = create_db_engine(database_url)
    return engine, sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def init_schema(engine) -> None:
    """Create Person 04 tables if they do not exist (for standalone SQLite/dev)."""
    from app.db import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db_session(session_factory) -> Generator[Session, None, None]:
    db = session_factory()
    try:
        yield db
    finally:
        db.close()
