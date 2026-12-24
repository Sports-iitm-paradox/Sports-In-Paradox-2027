from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Text, Integer, Float, UniqueConstraint, Index, text as sql_text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


def now_utc():
    return datetime.now(timezone.utc)

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(500))
    department_role: Mapped[str | None] = mapped_column(String(40), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    session_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    assignments: Mapped[list["EventAssignment"]] = relationship(back_populates="user", cascade="all, delete-orphan")

class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(150))
    category: Mapped[str] = mapped_column(String(40))  # PHYSICAL_SPORT, ATHLETICS, CHESS
    sport_type: Mapped[str] = mapped_column(String(80))
    competition_mode: Mapped[str] = mapped_column(String(20), default="OPEN", nullable=False)  # INTER_HOUSE or OPEN
    tagline: Mapped[str] = mapped_column(String(250), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    banner_url: Mapped[str] = mapped_column(String(500), default="")
    accent: Mapped[str] = mapped_column(String(30), default="#E7B84B")
    status: Mapped[str] = mapped_column(String(30), default="DRAFT")
    published: Mapped[bool] = mapped_column(Boolean, default=False)
    page_config: Mapped[str] = mapped_column(Text, default="{}")
    scoring_config: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    matches: Mapped[list["Match"]] = relationship(back_populates="event", cascade="all, delete-orphan")
    announcements: Mapped[list["Announcement"]] = relationship(back_populates="event", cascade="all, delete-orphan")
    sections: Mapped[list["CustomSection"]] = relationship(back_populates="event", cascade="all, delete-orphan")
    page_content: Mapped[list["EventPageContent"]] = relationship(cascade="all, delete-orphan")
    assignments: Mapped[list["EventAssignment"]] = relationship(back_populates="event", cascade="all, delete-orphan")

class EventAssignment(Base):
    __tablename__ = "event_assignments"
    __table_args__ = (UniqueConstraint("user_id", "event_id", "event_role", name="uq_user_event_role"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    event_role: Mapped[str] = mapped_column(String(40))
    permissions: Mapped[str] = mapped_column(Text, default="[]")
    user: Mapped[User] = relationship(back_populates="assignments")
    event: Mapped[Event] = relationship(back_populates="assignments")

class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (Index("ix_match_event_start", "event_id", "scheduled_at"), Index("ix_match_event_state_schedule", "event_id", "result_state", "scheduled_at"), Index("ix_match_event_status_schedule", "event_id", "status", "scheduled_at"), Index("ix_match_event_schedule_cursor", "event_id", "scheduled_at", sql_text("id DESC")), Index("ix_match_public_schedule_cursor", "scheduled_at", sql_text("id DESC")))
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(180))
    round_name: Mapped[str] = mapped_column(String(100), default="")
    group_name: Mapped[str] = mapped_column(String(80), default="")
    category_name: Mapped[str] = mapped_column(String(100), default="")
    participant_a: Mapped[str] = mapped_column(String(150))
    participant_b: Mapped[str] = mapped_column(String(150), default="")
    participant_a_house: Mapped[str] = mapped_column(String(120), default="")
    participant_b_house: Mapped[str] = mapped_column(String(120), default="")
    venue: Mapped[str] = mapped_column(String(180), default="To be announced")
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="UPCOMING")
    score: Mapped[str] = mapped_column(Text, default="{}")
    result_summary: Mapped[str] = mapped_column(String(300), default="")
    winner: Mapped[str] = mapped_column(String(150), default="")
    result_state: Mapped[str] = mapped_column(String(30), default="NONE") # NONE, SUBMITTED, APPROVED, PUBLISHED, REJECTED
    next_match_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    next_slot: Mapped[str] = mapped_column(String(1), default="")
    submitted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)
    event: Mapped[Event] = relationship(back_populates="matches")

class Announcement(Base):
    __tablename__ = "announcements"
    __table_args__ = (Index("ix_announcement_public_feed", "published", "created_at"), Index("ix_announcement_event_published", "event_id", "published"), Index("ix_announcement_public_cursor", "published", sql_text("created_at DESC"), sql_text("id DESC")), Index("ix_announcement_event_cursor", "event_id", sql_text("created_at DESC"), sql_text("id DESC")))
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(180))
    body: Mapped[str] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(String(20), default="NORMAL")
    published: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc, nullable=True)
    event: Mapped[Event] = relationship(back_populates="announcements")

class GeneralAnnouncement(Base):
    __tablename__ = "general_announcements"
    __table_args__ = (Index("ix_general_announcement_public_cursor", "published", sql_text("created_at DESC"), sql_text("id DESC")),)
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(180))
    body: Mapped[str] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(String(20), default="NORMAL")
    published: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc, nullable=True)

class PublicContact(Base):
    __tablename__ = "public_contacts"
    __table_args__ = (Index("ix_public_contact_scope_order", "event_id", "is_active", "sort_order", "id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int | None] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    title: Mapped[str] = mapped_column(String(120), default="")
    email: Mapped[str] = mapped_column(String(180), default="")
    phone: Mapped[str] = mapped_column(String(60), default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc, nullable=True)

class CustomSection(Base):
    __tablename__ = "custom_sections"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    section_type: Mapped[str] = mapped_column(String(30), default="RICH_TEXT")
    content: Mapped[str] = mapped_column(Text, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    visible: Mapped[bool] = mapped_column(Boolean, default=True)
    event: Mapped[Event] = relationship(back_populates="sections")

class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_event_created", "event_id", "created_at"), Index("ix_audit_created", "created_at"))
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    event_id: Mapped[int | None] = mapped_column(ForeignKey("events.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(60))
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detail: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class PerformanceResult(Base):
    __tablename__ = "performance_results"
    __table_args__ = (Index("ix_performance_event_category", "event_id", "category_name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    category_name: Mapped[str] = mapped_column(String(120))
    participant_name: Mapped[str] = mapped_column(String(160))
    house_name: Mapped[str] = mapped_column(String(120), default="")
    performance_label: Mapped[str] = mapped_column(String(100), default="Performance")
    performance_value: Mapped[float] = mapped_column(Float)
    performance_unit: Mapped[str] = mapped_column(String(30), default="")
    direction: Mapped[str] = mapped_column(String(10), default="ASC")  # ASC for time, DESC for distance/height
    note: Mapped[str] = mapped_column(String(300), default="")
    result_state: Mapped[str] = mapped_column(String(30), default="SUBMITTED")
    submitted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)


class EventPageContent(Base):
    """Structured, persistent content records for event-page modules."""
    __tablename__ = "event_page_content"
    __table_args__ = (Index("ix_event_page_content_event_kind", "event_id", "kind", "sort_order"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30), index=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str] = mapped_column(String(1000), default="")
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    visible: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)


class PlatformEvent(Base):
    """Durable change feed used by SSE clients; payloads contain no private data."""
    __tablename__ = "platform_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    action: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, index=True)

class IdempotencyRecord(Base):
    """Request de-duplication for critical write operations."""
    __tablename__ = "idempotency_records"
    __table_args__ = (UniqueConstraint("scope", "key", name="uq_idempotency_scope_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    scope: Mapped[str] = mapped_column(String(120), index=True)
    key: Mapped[str] = mapped_column(String(120))
    response_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
