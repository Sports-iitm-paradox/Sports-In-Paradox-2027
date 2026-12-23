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
    # create_all does not add indexes to tables that already existed before this release.
    expected_indexes = {
        "matches": {
            "ix_match_event_state_schedule": "CREATE INDEX IF NOT EXISTS ix_match_event_state_schedule ON matches (event_id, result_state, scheduled_at)",
            "ix_match_event_status_schedule": "CREATE INDEX IF NOT EXISTS ix_match_event_status_schedule ON matches (event_id, status, scheduled_at)",
        },
        "announcements": {
            "ix_announcement_public_feed": "CREATE INDEX IF NOT EXISTS ix_announcement_public_feed ON announcements (published, created_at)",
            "ix_announcement_event_published": "CREATE INDEX IF NOT EXISTS ix_announcement_event_published ON announcements (event_id, published)",
        },
        "audit_logs": {
            "ix_audit_event_created": "CREATE INDEX IF NOT EXISTS ix_audit_event_created ON audit_logs (event_id, created_at)",
            "ix_audit_created": "CREATE INDEX IF NOT EXISTS ix_audit_created ON audit_logs (created_at)",
        },
    }
    with engine.begin() as connection:
        for table_name, indexes in expected_indexes.items():
            existing_indexes = {item["name"] for item in inspect(engine).get_indexes(table_name)}
            for index_name, statement in indexes.items():
                if index_name not in existing_indexes:
                    connection.execute(text(statement))
        if "competition_mode" not in event_columns:
            connection.execute(text("ALTER TABLE events ADD COLUMN competition_mode VARCHAR(20) NOT NULL DEFAULT 'OPEN'"))
        if "participant_a_house" not in match_columns:
            connection.execute(text("ALTER TABLE matches ADD COLUMN participant_a_house VARCHAR(120) NOT NULL DEFAULT ''"))
        if "participant_b_house" not in match_columns:
            connection.execute(text("ALTER TABLE matches ADD COLUMN participant_b_house VARCHAR(120) NOT NULL DEFAULT ''"))
        if "group_name" not in match_columns:
            connection.execute(text("ALTER TABLE matches ADD COLUMN group_name VARCHAR(80) NOT NULL DEFAULT ''"))
        if "next_match_id" not in match_columns:
            connection.execute(text("ALTER TABLE matches ADD COLUMN next_match_id INTEGER NULL"))
        if "next_slot" not in match_columns:
            connection.execute(text("ALTER TABLE matches ADD COLUMN next_slot VARCHAR(1) NOT NULL DEFAULT ''"))
        # Canonicalise the historic house spelling without deleting or rebuilding records.
        connection.execute(text("UPDATE matches SET participant_a_house = 'Pichavaram' WHERE lower(trim(participant_a_house)) = 'pichavram'"))
        connection.execute(text("UPDATE matches SET participant_b_house = 'Pichavaram' WHERE lower(trim(participant_b_house)) = 'pichavram'"))
        connection.execute(text("UPDATE performance_results SET house_name = 'Pichavaram' WHERE lower(trim(house_name)) = 'pichavram'"))
        connection.execute(text("UPDATE events SET page_config = replace(page_config, 'Pichavram', 'Pichavaram') WHERE page_config LIKE '%Pichavram%'"))
