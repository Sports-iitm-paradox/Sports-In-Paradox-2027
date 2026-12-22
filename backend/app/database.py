"""Database engine setup for local SQLite and production PostgreSQL."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from .config import settings


def normalize_database_url(url: str) -> str:
    """Use Psycopg 3 for common Postgres URLs copied from hosting providers."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://"):]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://"):]
    return cleaned


DATABASE_URL = normalize_database_url(settings.database_url)
IS_SQLITE = DATABASE_URL.startswith("sqlite")
connect_args = {"check_same_thread": False} if IS_SQLITE else {"prepare_threshold": None}
engine_options = {
    "connect_args": connect_args,
    "pool_pre_ping": True,
}
if not IS_SQLITE:
    # Keep the per-instance pool deliberately small. This works well with
    # Neon/PgBouncer pooled connection strings and prevents connection spikes.
    engine_options.update(pool_size=2, max_overflow=1, pool_recycle=300, pool_use_lifo=True, pool_timeout=10)

engine = create_engine(DATABASE_URL, **engine_options)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
