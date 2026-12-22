"""Explicit database schema initialization for local setup and Neon bootstrap."""
from __future__ import annotations

from sqlalchemy import inspect, text

from .database import Base, engine
from . import models  # noqa: F401 - registers every model with Base.metadata


def initialize_schema() -> None:
    """Create missing tables and apply the small forward-compatibility changes.

    This function is deliberately not called during module import or API requests.
    Run it once from the CLI against the Neon direct connection before deployment.
    """
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    event_columns = {column["name"] for column in inspector.get_columns("events")}
    match_columns = {column["name"] for column in inspector.get_columns("matches")}
    with engine.begin() as connection:
        if "competition_mode" not in event_columns:
            connection.execute(text("ALTER TABLE events ADD COLUMN competition_mode VARCHAR(20) NOT NULL DEFAULT 'OPEN'"))
        if "participant_a_house" not in match_columns:
            connection.execute(text("ALTER TABLE matches ADD COLUMN participant_a_house VARCHAR(120) NOT NULL DEFAULT ''"))
        if "participant_b_house" not in match_columns:
            connection.execute(text("ALTER TABLE matches ADD COLUMN participant_b_house VARCHAR(120) NOT NULL DEFAULT ''"))
        if "group_name" not in match_columns:
            connection.execute(text("ALTER TABLE matches ADD COLUMN group_name VARCHAR(80) NOT NULL DEFAULT ''"))
