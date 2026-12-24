"""Explicit database schema initialization for local setup and Neon bootstrap."""
from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import inspect, text

from .database import Base, engine
from . import models  # noqa: F401 - registers every model with Base.metadata


def _add_column_if_missing(connection, table_name: str, column_name: str, definition: str) -> None:
    columns = {column["name"] for column in inspect(connection).get_columns(table_name)}
    if column_name not in columns:
        connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {definition}"))


def _migrate_v1(connection) -> None:
    """Bring older installs forward and add revocation state for user sessions."""
    _add_column_if_missing(connection, "users", "session_version", "session_version INTEGER NOT NULL DEFAULT 0")
    _add_column_if_missing(connection, "events", "competition_mode", "competition_mode VARCHAR(20) NOT NULL DEFAULT 'OPEN'")
    _add_column_if_missing(connection, "matches", "participant_a_house", "participant_a_house VARCHAR(120) NOT NULL DEFAULT ''")
    _add_column_if_missing(connection, "matches", "participant_b_house", "participant_b_house VARCHAR(120) NOT NULL DEFAULT ''")
    _add_column_if_missing(connection, "matches", "group_name", "group_name VARCHAR(80) NOT NULL DEFAULT ''")
    _add_column_if_missing(connection, "matches", "next_match_id", "next_match_id INTEGER NULL")
    _add_column_if_missing(connection, "matches", "next_slot", "next_slot VARCHAR(1) NOT NULL DEFAULT ''")

    expected_indexes = {
        "matches": {
            "ix_match_event_start": "CREATE INDEX IF NOT EXISTS ix_match_event_start ON matches (event_id, scheduled_at)",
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
        "performance_results": {
            "ix_performance_event_category": "CREATE INDEX IF NOT EXISTS ix_performance_event_category ON performance_results (event_id, category_name)",
        },
        "event_page_content": {
            "ix_event_page_content_event_kind": "CREATE INDEX IF NOT EXISTS ix_event_page_content_event_kind ON event_page_content (event_id, kind, sort_order)",
        },
    }
    for indexes in expected_indexes.values():
        for statement in indexes.values():
            connection.execute(text(statement))

    # Canonicalise historical values once as part of the tracked revision.
    connection.execute(text("UPDATE matches SET participant_a_house = 'Pichavaram' WHERE lower(trim(participant_a_house)) = 'pichavram'"))
    connection.execute(text("UPDATE matches SET participant_b_house = 'Pichavaram' WHERE lower(trim(participant_b_house)) = 'pichavram'"))
    connection.execute(text("UPDATE performance_results SET house_name = 'Pichavaram' WHERE lower(trim(house_name)) = 'pichavram'"))
    connection.execute(text("UPDATE events SET page_config = replace(page_config, 'Pichavram', 'Pichavaram') WHERE page_config LIKE '%Pichavram%'"))


def _migrate_v2(connection) -> None:
    """Add edit tracking to announcements created before the workflow upgrade."""
    _add_column_if_missing(
        connection,
        "announcements",
        "updated_at",
        "updated_at TIMESTAMP NULL",
    )
    connection.execute(text("UPDATE announcements SET updated_at = created_at"))


def _migrate_v3(connection) -> None:
    """Support stable, bounded ordering for large public and admin feeds."""
    statements = (
        "CREATE INDEX IF NOT EXISTS ix_match_event_schedule_cursor ON matches (event_id, scheduled_at, id DESC)",
        "CREATE INDEX IF NOT EXISTS ix_match_public_schedule_cursor ON matches (scheduled_at, id DESC)",
        "CREATE INDEX IF NOT EXISTS ix_announcement_public_cursor ON announcements (published, created_at DESC, id DESC)",
        "CREATE INDEX IF NOT EXISTS ix_announcement_event_cursor ON announcements (event_id, created_at DESC, id DESC)",
    )
    for statement in statements:
        connection.execute(text(statement))


def _migrate_v4(connection) -> None:
    """Index department notices and scoped public contact directories."""
    statements = (
        "CREATE INDEX IF NOT EXISTS ix_general_announcement_public_cursor ON general_announcements (published, created_at DESC, id DESC)",
        "CREATE INDEX IF NOT EXISTS ix_public_contact_scope_order ON public_contacts (event_id, is_active, sort_order, id)",
    )
    for statement in statements:
        connection.execute(text(statement))


MIGRATIONS = (
    (1, "legacy compatibility and revocable sessions", _migrate_v1),
    (2, "announcement edit tracking", _migrate_v2),
    (3, "stable indexes for paginated feeds", _migrate_v3),
    (4, "department announcements and public contact directories", _migrate_v4),
)


def initialize_schema() -> None:
    """Create missing tables and apply each numbered forward migration once.

    This function is deliberately not called during module import or API requests.
    Run it once from the CLI against the Neon direct connection before deployment.
    """
    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "version INTEGER PRIMARY KEY, name VARCHAR(160) NOT NULL, applied_at TIMESTAMP NOT NULL)"
        ))
        applied = set(connection.execute(text("SELECT version FROM schema_migrations")).scalars().all())
        for version, name, migrate in MIGRATIONS:
            if version in applied:
                continue
            migrate(connection)
            connection.execute(
                text("INSERT INTO schema_migrations (version, name, applied_at) VALUES (:version, :name, :applied_at)"),
                {"version": version, "name": name, "applied_at": datetime.now(timezone.utc).isoformat()},
            )
