from __future__ import annotations
import json, re, asyncio, logging
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import FastAPI, Depends, HTTPException, status, Request, Header, Query
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select, desc, text, or_, func, union_all, literal, cast, null, String, Integer
from sqlalchemy.exc import SQLAlchemyError, IntegrityError, TimeoutError as SQLAlchemyPoolTimeout
from sqlalchemy.orm import Session, selectinload

from .config import settings, validate_runtime_settings
from .database import get_db, SessionLocal
from . import models
from .security import hash_password, verify_password, create_access_token, decode_access_token
from .content_schema import PageContentIn, PageContentPatch, SectionIn, SectionPatch, validate_page_content_metadata

# Database schema is initialized explicitly with `python -m app.cli init-db` before deployment.
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Independent tournament information and event administration platform.",
    docs_url=None if settings.app_env == "production" else "/docs",
    redoc_url=None if settings.app_env == "production" else "/redoc",
    openapi_url=None if settings.app_env == "production" else "/openapi.json",
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False, allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"], allow_headers=["Authorization", "Content-Type", "Idempotency-Key"], expose_headers=["Retry-After"], max_age=600)


@app.middleware("http")
async def add_security_headers(request, call_next):
    # Vercel imports this module during build-time entrypoint discovery. Keep
    # the FastAPI instance importable without production environment variables,
    # then fail closed at request time if production configuration is unsafe.
    if settings.app_env == "production":
        try:
            validate_runtime_settings()
        except RuntimeError:
            return JSONResponse(
                status_code=503,
                content={"detail": "Production API configuration is incomplete or invalid. Check Vercel environment variables."},
                headers={"Cache-Control": "no-store, max-age=0"},
            )
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if settings.app_env == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    if request.url.path.startswith(("/api/admin", "/api/auth", "/api/public")):
        response.headers["Cache-Control"] = "no-store, max-age=0, must-revalidate"
        response.headers["Pragma"] = "no-cache"
    return response


@app.exception_handler(SQLAlchemyPoolTimeout)
async def handle_database_pool_timeout(request: Request, exc: SQLAlchemyPoolTimeout):
    logging.getLogger("uvicorn.error").warning(
        "Database connection pool saturated for %s %s", request.method, request.url.path
    )
    return JSONResponse(
        status_code=503,
        content={"detail": "The database is busy. Please try again shortly."},
        headers={"Retry-After": "2", "Cache-Control": "no-store, max-age=0"},
    )

bearer = HTTPBearer(auto_error=False)
DEPARTMENT_ROLES = {"CORE", "DEPUTY_CORE", "SUPER_COORDINATOR", "COORDINATOR", "VOLUNTEER"}
DEPARTMENT_PUBLISHER_ROLES = {"CORE", "DEPUTY_CORE", "SUPER_COORDINATOR", "COORDINATOR"}
EVENT_ROLES = {"EVENT_HEAD", "EVENT_DEPUTY_HEAD", "EVENT_VOLUNTEER"}
ALLOWED_EVENT_PERMISSIONS = {"view", "edit_content", "manage_fixtures", "submit_results", "approve_results", "publish", "manage_announcements", "manage_sections", "manage_event_team"}
CATEGORIES = {"PHYSICAL_SPORT", "ATHLETICS", "CHESS"}
COMPETITION_MODES = {"INTER_HOUSE", "OPEN"}
HOUSE_NAMES = [
    "Sundarbans", "Saranda", "Nilgiri", "Nallamala", "Pichavaram", "Bandipur",
    "Wayanad", "Namdapha", "Gir", "Kaziranga", "Corbett", "Kanha",
]
HOUSE_LOOKUP = {name.casefold(): name for name in HOUSE_NAMES}
# Historical typo accepted as input only; canonical value is always Pichavaram.
HOUSE_LOOKUP["pichavram"] = "Pichavaram"

def canonical_house_name(value: str | None) -> str | None:
    if not value or not value.strip():
        return None
    return HOUSE_LOOKUP.get(value.strip().casefold())
DEFAULT_PERMISSIONS = {
    "SUPER_COORDINATOR": ["view", "edit_content", "manage_fixtures", "submit_results", "approve_results", "publish", "manage_announcements", "manage_sections", "manage_event_team"],
    "COORDINATOR": ["view", "edit_content", "manage_fixtures", "submit_results", "manage_announcements", "manage_sections"],
    "VOLUNTEER": ["view", "submit_results"],
    "EVENT_HEAD": ["view", "edit_content", "manage_fixtures", "submit_results", "approve_results", "publish", "manage_announcements", "manage_sections", "manage_event_team"],
    "EVENT_DEPUTY_HEAD": ["view", "edit_content", "manage_fixtures", "submit_results", "approve_results", "publish", "manage_announcements", "manage_sections", "manage_event_team"],
    "EVENT_VOLUNTEER": ["view", "submit_results"],
}

# ----- Schemas -----
class LoginIn(BaseModel):
    email: str
    password: str

class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=12, max_length=200)

class EventIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    slug: str | None = None
    category: str
    sport_type: str = Field(min_length=2, max_length=80)
    competition_mode: Literal["INTER_HOUSE", "OPEN"] = "OPEN"
    tagline: str = ""
    description: str = ""
    banner_url: str = ""
    accent: str = "#E7B84B"
    published: bool = False
    status: str = "DRAFT"
    page_config: dict[str, Any] = Field(default_factory=dict)
    scoring_config: dict[str, Any] = Field(default_factory=dict)

class EventPatch(BaseModel):
    name: str | None = None
    competition_mode: Literal["INTER_HOUSE", "OPEN"] | None = None
    tagline: str | None = None
    description: str | None = None
    banner_url: str | None = None
    accent: str | None = None
    published: bool | None = None
    status: str | None = None
    page_config: dict[str, Any] | None = None
    scoring_config: dict[str, Any] | None = None

class UserIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str
    password: str = Field(min_length=12, max_length=200)
    department_role: str | None = None

class AssignmentIn(BaseModel):
    user_id: int
    event_id: int
    event_role: str
    permissions: list[str] | None = None

class AssignmentPatch(BaseModel):
    permissions: list[str]

class MatchIn(BaseModel):
    title: str
    round_name: str = ""
    group_name: str = ""
    category_name: str = ""
    participant_a: str = Field(min_length=1, max_length=150)
    participant_b: str = Field(default="", max_length=150)
    participant_a_house: str = Field(default="", max_length=120)
    participant_b_house: str = Field(default="", max_length=120)
    venue: str = "To be announced"
    scheduled_at: datetime | None = None
    status: Literal["DRAFT", "UPCOMING", "LIVE", "IN_PROGRESS", "CANCELLED", "POSTPONED"] = "UPCOMING"

class MatchPatch(BaseModel):
    title: str | None = None
    round_name: str | None = None
    group_name: str | None = None
    category_name: str | None = None
    participant_a: str | None = Field(default=None, min_length=1, max_length=150)
    participant_b: str | None = Field(default=None, min_length=1, max_length=150)
    # House affiliation is distinct from the displayed participant name (e.g. a
    # named badminton pair representing Sundarbans).
    participant_a_house: str | None = Field(default=None, max_length=120)
    participant_b_house: str | None = Field(default=None, max_length=120)
    venue: str | None = None
    scheduled_at: datetime | None = None
    status: Literal["UPCOMING", "LIVE", "IN_PROGRESS", "CANCELLED", "POSTPONED"] | None = None

class ResultIn(BaseModel):
    score: dict[str, Any] = Field(default_factory=dict)
    result_summary: str = ""
    winner: str = ""

class PerformanceIn(BaseModel):
    category_name: str = Field(min_length=1, max_length=120)
    participant_name: str = Field(min_length=1, max_length=160)
    house_name: str = ""
    performance_label: str = "Performance"
    performance_value: float = Field(gt=0)
    performance_unit: str = ""
    direction: str = "ASC"
    note: str = ""

class AnnouncementIn(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    body: str = Field(min_length=1, max_length=8000)
    priority: Literal["NORMAL", "IMPORTANT", "URGENT"] = "NORMAL"

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Announcement title cannot be blank")
        return cleaned

    @field_validator("body")
    @classmethod
    def body_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Announcement message cannot be blank")
        return cleaned

class AnnouncementPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=180)
    body: str | None = Field(default=None, min_length=1, max_length=8000)
    priority: Literal["NORMAL", "IMPORTANT", "URGENT"] | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Announcement title cannot be blank")
        return cleaned

    @field_validator("body")
    @classmethod
    def body_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Announcement message cannot be blank")
        return cleaned

class PublicContactIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    title: str = Field(default="", max_length=120)
    email: str = Field(default="", max_length=180)
    phone: str = Field(default="", max_length=60)
    sort_order: int = Field(default=0, ge=0, le=500)
    is_active: bool = True

    @field_validator("name", "title", "email", "phone")
    @classmethod
    def trim_contact_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("email")
    @classmethod
    def validate_contact_email(cls, value: str) -> str:
        if value and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address")
        return value.lower()

    @model_validator(mode="after")
    def require_contact_method(self):
        if not self.email and not self.phone:
            raise ValueError("Add an email address or phone number")
        return self

def serialize_page_content(item: models.EventPageContent):
    return {"id": item.id, "event_id": item.event_id, "kind": item.kind, "title": item.title, "description": item.description, "url": item.url, "metadata": _json(item.metadata_json, {}), "sort_order": item.sort_order, "visible": item.visible, "updated_at": item.updated_at.isoformat() if item.updated_at else None}

# ----- Serialization and access control -----
def _json(s: str | None, default):
    try: return json.loads(s or "")
    except Exception: return default

def serialize_user(user: models.User):
    return {"id": user.id, "name": user.name, "email": user.email, "department_role": user.department_role, "is_active": user.is_active,
            "assignments": [{"id": a.id, "event_id": a.event_id, "event_name": a.event.name, "event_role": a.event_role, "permissions": _json(a.permissions, [])} for a in user.assignments]}

def serialize_event(event: models.Event, include_private: bool = False):
    cfg = _json(event.page_config, {})
    scoring = _json(event.scoring_config, {})
    result = {"id": event.id, "slug": event.slug, "name": event.name, "category": event.category, "sport_type": event.sport_type, "competition_mode": event.competition_mode or "OPEN",
              "tagline": event.tagline, "description": event.description, "banner_url": event.banner_url, "accent": event.accent,
              "status": event.status, "published": event.published, "page_config": cfg, "scoring_config": scoring,
              "sections": [{"id": s.id, "title": s.title, "section_type": s.section_type, "content": s.content, "sort_order": s.sort_order, "visible": s.visible}
                           for s in sorted(event.sections, key=lambda x: x.sort_order) if include_private or s.visible],
              "page_content": [serialize_page_content(item) for item in sorted(event.page_content, key=lambda x: (x.kind, x.sort_order, x.id)) if include_private or item.visible]}
    return result

def serialize_match(m: models.Match, public: bool = False):
    result_visible = not public or m.result_state == "PUBLISHED"
    public_status = m.status if result_visible or m.status not in {"RESULT_SUBMITTED"} else "UPCOMING"
    # LIVE is the single canonical active-match state. IN_PROGRESS remains
    # accepted at the API boundary for older clients, but is never displayed.
    if public_status == "IN_PROGRESS":
        public_status = "LIVE"
    inter_house = bool(m.event and (m.event.competition_mode or "OPEN") == "INTER_HOUSE")
    side_a_house = m.participant_a_house or (canonical_house_name(m.participant_a) if inter_house else "") or ""
    side_b_house = m.participant_b_house or (canonical_house_name(m.participant_b) if inter_house else "") or ""
    return {"id": m.id, "event_id": m.event_id, "title": m.title, "round_name": m.round_name, "group_name": m.group_name or "", "category_name": m.category_name,
            "participant_a": side_a_house if inter_house else m.participant_a, "participant_b": side_b_house if inter_house else m.participant_b, "participant_a_house": side_a_house, "participant_b_house": side_b_house, "venue": m.venue,
            "scheduled_at": m.scheduled_at.isoformat() if m.scheduled_at else None, "status": public_status,
            "score": _json(m.score, {}) if result_visible else {}, "result_summary": m.result_summary if result_visible else "",
            "winner": m.winner if result_visible else "", "result_state": m.result_state if result_visible else "NONE", "next_match_id": m.next_match_id, "next_slot": m.next_slot,
            "updated_at": m.updated_at.isoformat() if m.updated_at else None}

def serialize_performance(p: models.PerformanceResult, public: bool = False):
    return {"id": p.id, "event_id": p.event_id, "category_name": p.category_name, "participant_name": p.participant_name,
            "house_name": p.house_name, "performance_label": p.performance_label, "performance_value": p.performance_value,
            "performance_unit": p.performance_unit, "direction": p.direction, "note": p.note,
            "result_state": p.result_state if not public or p.result_state == "PUBLISHED" else "NONE",
            "updated_at": p.updated_at.isoformat() if p.updated_at else None}

def serialize_announcement(a: models.Announcement):
    return {"id": a.id, "event_id": a.event_id, "title": a.title, "body": a.body, "priority": a.priority,
            "published": a.published, "created_at": a.created_at.isoformat() if a.created_at else None,
            "updated_at": a.updated_at.isoformat() if a.updated_at else None, "scope": "EVENT"}

def serialize_general_announcement(a: models.GeneralAnnouncement):
    return {"id": a.id, "event_id": None, "title": a.title, "body": a.body, "priority": a.priority,
            "published": a.published, "created_at": a.created_at.isoformat() if a.created_at else None,
            "updated_at": a.updated_at.isoformat() if a.updated_at else None, "event_name": "Sports Department",
            "event_slug": "", "scope": "GENERAL"}

def serialize_contact(contact: models.PublicContact):
    return {"id": contact.id, "event_id": contact.event_id, "name": contact.name, "title": contact.title,
            "email": contact.email, "phone": contact.phone, "sort_order": contact.sort_order,
            "is_active": contact.is_active, "updated_at": contact.updated_at.isoformat() if contact.updated_at else None}

def log_action(db: Session, actor: models.User | None, action: str, entity_type: str, entity_id: int | None, event_id: int | None = None, detail: dict | None = None):
    db.add(models.AuditLog(actor_id=actor.id if actor else None, event_id=event_id, action=action, entity_type=entity_type,
                           entity_id=entity_id, detail=json.dumps(detail or {})))
    # The outbox row commits atomically with the domain mutation and audit log.
    db.add(models.PlatformEvent(event_id=event_id, entity_type=entity_type, entity_id=entity_id, action=action))

def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> models.User:
    if not creds:
        raise HTTPException(status_code=401, detail="Sign in to access the management portal")
    user_id, token_version = decode_access_token(creds.credentials)
    user = db.get(models.User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="This account is unavailable")
    if user.session_version != token_version:
        raise HTTPException(status_code=401, detail="This sign-in session has expired. Please sign in again.")
    return user

def is_root(user: models.User) -> bool:
    return user.department_role in {"CORE", "DEPUTY_CORE"}

def assignments_for(user: models.User, event_id: int, db: Session) -> list[models.EventAssignment]:
    return db.scalars(select(models.EventAssignment).where(models.EventAssignment.user_id == user.id, models.EventAssignment.event_id == event_id)).all()

def has_permission(user: models.User, event_id: int, permission: str, db: Session) -> bool:
    if is_root(user): return True
    assignments = assignments_for(user, event_id, db)
    if not assignments: return False
    permissions = set().union(*[set(_json(a.permissions, [])) for a in assignments])
    return "*" in permissions or permission in permissions or (permission == "view" and bool(permissions))

def require_event_permission(user: models.User, event_id: int, permission: str, db: Session):
    if not has_permission(user, event_id, permission, db):
        raise HTTPException(status_code=403, detail=f"You do not have {permission.replace('_', ' ')} access to this event")

def require_root(user: models.User):
    if not is_root(user): raise HTTPException(status_code=403, detail="Only Core or Deputy Core can perform this action")

def require_department_publisher(user: models.User):
    if user.department_role not in DEPARTMENT_PUBLISHER_ROLES:
        raise HTTPException(status_code=403, detail="Only Sports Core, Sports Deputy Core, Super Coordinators, and Coordinators can manage department-wide announcements or contacts")

def slugify(value: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", value.lower())).strip("-")

# ----- Authentication -----
@app.post("/api/auth/login")
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(models.User).where(models.User.email == payload.email.lower().strip()))
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    return {"access_token": create_access_token(user.id, user.session_version), "token_type": "bearer", "user": serialize_user(user)}

@app.get("/api/auth/me")
def me(user: models.User = Depends(current_user)):
    return serialize_user(user)

@app.post("/api/auth/change-password")
def change_password(payload: PasswordChange, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="Choose a password different from the current one")
    user.password_hash = hash_password(payload.new_password)
    user.session_version += 1
    log_action(db, user, "PASSWORD_CHANGED", "USER", user.id)
    db.commit()
    return {
        "ok": True,
        "message": "Password updated. Other sign-in sessions were revoked.",
        "access_token": create_access_token(user.id, user.session_version),
        "token_type": "bearer",
    }

# ----- Public portal: no authentication -----
@app.get("/api/public/houses")
def public_houses():
    return [{"name": name, "slug": name.casefold()} for name in HOUSE_NAMES]

def serialize_public_fixture(match: models.Match):
    return {
        **serialize_match(match, public=True),
        "event_name": match.event.name,
        "event_slug": match.event.slug,
        "sport_type": match.event.sport_type,
        "category": match.event.category,
        "competition_mode": match.event.competition_mode or "OPEN",
    }


@app.get("/api/public/home")
def public_home(db: Session = Depends(get_db)):
    """Load the public portal's primary feeds with one short-lived DB session."""
    events = db.scalars(
        select(models.Event)
        .options(selectinload(models.Event.sections), selectinload(models.Event.page_content))
        .where(models.Event.published.is_(True))
        .order_by(models.Event.category, models.Event.name)
    ).all()
    fixtures = db.scalars(
        select(models.Match)
        .join(models.Event)
        .options(selectinload(models.Match.event))
        .where(models.Event.published.is_(True), models.Match.status != "DRAFT")
        .order_by(models.Match.scheduled_at.asc().nulls_last(), models.Match.id.desc())
        .limit(101)
    ).all()
    announcements = public_announcements(limit=31, offset=0, q="", priority="", event_id=None, scope="ALL", db=db)
    return {
        "events": [serialize_event(event) for event in events],
        "fixtures": [serialize_public_fixture(match) for match in fixtures[:100]],
        "fixture_has_more": len(fixtures) > 100,
        "announcements": announcements[:30],
        "announcement_has_more": len(announcements) > 30,
    }


@app.get("/api/public/events")
def public_events(db: Session = Depends(get_db)):
    events = db.scalars(
        select(models.Event)
        .options(selectinload(models.Event.sections), selectinload(models.Event.page_content))
        .where(models.Event.published.is_(True))
        .order_by(models.Event.category, models.Event.name)
    ).all()
    return [serialize_event(e) for e in events]

@app.get("/api/public/events/{slug}")
def public_event(slug: str, db: Session = Depends(get_db)):
    event = db.scalar(
        select(models.Event)
        .options(selectinload(models.Event.sections), selectinload(models.Event.page_content))
        .where(models.Event.slug == slug, models.Event.published.is_(True))
    )
    if not event: raise HTTPException(status_code=404, detail="Event not found")
    data = serialize_event(event)
    matches = db.scalars(
        select(models.Match).where(models.Match.event_id == event.id, models.Match.status != "DRAFT")
        .order_by(models.Match.scheduled_at.asc().nulls_last(), models.Match.id.desc()).limit(51)
    ).all()
    data["matches"] = [serialize_match(m, public=True) for m in matches[:50]]
    data["matches_has_more"] = len(matches) > 50
    data["matches_count"] = db.scalar(select(func.count()).select_from(models.Match).where(models.Match.event_id == event.id, models.Match.status != "DRAFT")) or 0
    data["published_results_count"] = db.scalar(select(func.count()).select_from(models.Match).where(models.Match.event_id == event.id, models.Match.result_state == "PUBLISHED")) or 0
    announcements = db.scalars(
        select(models.Announcement).where(models.Announcement.event_id == event.id, models.Announcement.published.is_(True))
        .order_by(desc(models.Announcement.created_at), desc(models.Announcement.id)).limit(31)
    ).all()
    data["announcements"] = [serialize_announcement(a) for a in announcements[:30]]
    data["announcements_has_more"] = len(announcements) > 30
    data["contacts"] = [serialize_contact(contact) for contact in db.scalars(
        select(models.PublicContact).where(models.PublicContact.event_id == event.id, models.PublicContact.is_active.is_(True))
        .order_by(models.PublicContact.sort_order, models.PublicContact.name)
    ).all()]

    # Standings are calculated from all published results but returned as a
    # compact aggregate, so event pages do not need to download every fixture.
    scoring = _json(event.scoring_config, {})
    if not isinstance(scoring, dict):
        scoring = {}
    page_config = _json(event.page_config, {})
    try:
        points_per_win = float(scoring.get("points_per_win", 3))
    except (TypeError, ValueError):
        points_per_win = 3
    try:
        points_per_draw = float(scoring.get("points_per_draw", 1))
    except (TypeError, ValueError):
        points_per_draw = 1
    house_groups = page_config.get("house_groups", []) if isinstance(page_config, dict) else []
    house_to_group: dict[str, str] = {}
    standing_groups: dict[str, dict[str, dict[str, Any]]] = {}

    def standing_row(rows: dict[str, dict[str, Any]], team: str):
        if team not in rows:
            rows[team] = {"team": team, "played": 0, "won": 0, "drawn": 0, "lost": 0, "points": 0}
        return rows[team]

    if (event.competition_mode or "OPEN") == "INTER_HOUSE" and isinstance(house_groups, list):
        for group in house_groups:
            if not isinstance(group, dict) or not isinstance(group.get("houses"), list):
                continue
            group_name = str(group.get("name") or "Overall")
            rows = standing_groups.setdefault(group_name, {})
            for house in group["houses"]:
                canonical = canonical_house_name(str(house)) or str(house)
                house_to_group[canonical] = group_name
                standing_row(rows, canonical)
    published_matches = db.scalars(
        select(models.Match).where(models.Match.event_id == event.id, models.Match.result_state == "PUBLISHED")
    ).all()
    for match in published_matches:
        if not match.participant_a or not match.participant_b:
            continue
        if (event.competition_mode or "OPEN") == "INTER_HOUSE":
            team_a = canonical_house_name(match.participant_a_house) or canonical_house_name(match.participant_a) or match.participant_a
            team_b = canonical_house_name(match.participant_b_house) or canonical_house_name(match.participant_b) or match.participant_b
        else:
            team_a, team_b = match.participant_a, match.participant_b
        assigned_a, assigned_b = house_to_group.get(team_a), house_to_group.get(team_b)
        inferred_group = assigned_a if assigned_a and assigned_a == assigned_b else "Overall"
        group_name = (match.group_name or inferred_group).strip() or "Overall"
        rows = standing_groups.setdefault(group_name, {})
        row_a, row_b = standing_row(rows, team_a), standing_row(rows, team_b)
        row_a["played"] += 1; row_b["played"] += 1
        if match.winner in {match.participant_a, team_a}:
            row_a["won"] += 1; row_a["points"] += points_per_win; row_b["lost"] += 1
        elif match.winner in {match.participant_b, team_b}:
            row_b["won"] += 1; row_b["points"] += points_per_win; row_a["lost"] += 1
        else:
            row_a["drawn"] += 1; row_b["drawn"] += 1
            row_a["points"] += points_per_draw; row_b["points"] += points_per_draw
    data["standings"] = [
        {"name": name, "rows": sorted(rows.values(), key=lambda row: (-row["points"], -row["won"], -row["drawn"], row["team"].casefold()))}
        for name, rows in sorted(standing_groups.items())
    ]
    performances = db.scalars(select(models.PerformanceResult).where(models.PerformanceResult.event_id == event.id, models.PerformanceResult.result_state == "PUBLISHED").order_by(models.PerformanceResult.category_name)).all()
    grouped: dict[str, list[models.PerformanceResult]] = {}
    for p in performances: grouped.setdefault(p.category_name, []).append(p)
    data["performances"] = []
    for category, rows in grouped.items():
        reverse = rows[0].direction.upper() == "DESC"
        rows.sort(key=lambda r: r.performance_value, reverse=reverse)
        for rank, row in enumerate(rows, 1):
            item = serialize_performance(row, public=True); item["rank"] = rank; data["performances"].append(item)
    return data


@app.get("/api/public/contacts")
def public_contacts(db: Session = Depends(get_db)):
    contacts = db.scalars(
        select(models.PublicContact).where(models.PublicContact.event_id.is_(None), models.PublicContact.is_active.is_(True))
        .order_by(models.PublicContact.sort_order, models.PublicContact.name)
    ).all()
    return {"department_email": "sports@iitmparadox.org", "contacts": [serialize_contact(contact) for contact in contacts]}


@app.get("/api/public/events/{slug}/matches")
def public_event_matches(
    slug: str,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    db: Session = Depends(get_db),
):
    event = db.scalar(select(models.Event.id).where(models.Event.slug == slug, models.Event.published.is_(True)))
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    rows = db.scalars(
        select(models.Match).where(models.Match.event_id == event, models.Match.status != "DRAFT")
        .order_by(models.Match.scheduled_at.asc().nulls_last(), models.Match.id.desc()).limit(limit).offset(offset)
    ).all()
    return [serialize_match(match, public=True) for match in rows]

@app.get("/api/public/fixtures")
def public_fixtures(limit: int = Query(default=100, ge=1, le=100), offset: int = Query(default=0, ge=0, le=100000), db: Session = Depends(get_db)):
    """Public fixture feed for the match centre. Result details are redacted until published."""
    rows = db.scalars(
        select(models.Match)
        .join(models.Event)
        .options(selectinload(models.Match.event))
        .where(models.Event.published.is_(True), models.Match.status != "DRAFT")
        .order_by(models.Match.scheduled_at.asc().nulls_last(), models.Match.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [serialize_public_fixture(match) for match in rows]


@app.get("/api/public/matches/{match_id}")
def public_match_detail(match_id: int, db: Session = Depends(get_db)):
    match = db.get(models.Match, match_id)
    if not match or match.status == "DRAFT":
        raise HTTPException(status_code=404, detail="Match not found")
    event = db.get(models.Event, match.event_id)
    if not event or not event.published:
        raise HTTPException(status_code=404, detail="Match not found")
    return {
        **serialize_match(match, public=True),
        "event_name": event.name,
        "event_slug": event.slug,
        "sport_type": event.sport_type,
        "category": event.category,
        "competition_mode": event.competition_mode or "OPEN",
        "event_tagline": event.tagline,
    }

@app.get("/api/public/announcements")
def public_announcements(
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    q: str = Query(default="", max_length=100),
    priority: str = Query(default="", max_length=20),
    event_id: int | None = Query(default=None, ge=1),
    scope: Literal["ALL", "EVENT", "GENERAL"] = Query(default="ALL"),
    db: Session = Depends(get_db),
):
    event_feed = select(
        models.Announcement.id.label("id"), models.Announcement.event_id.label("event_id"),
        models.Announcement.title.label("title"), models.Announcement.body.label("body"),
        models.Announcement.priority.label("priority"), models.Announcement.published.label("published"),
        models.Announcement.created_at.label("created_at"), models.Announcement.updated_at.label("updated_at"),
        models.Event.name.label("event_name"), models.Event.slug.label("event_slug"), literal("EVENT").label("scope"),
    ).join(models.Event).where(models.Announcement.published.is_(True), models.Event.published.is_(True))
    general_feed = select(
        models.GeneralAnnouncement.id.label("id"), cast(null(), Integer).label("event_id"),
        models.GeneralAnnouncement.title.label("title"), models.GeneralAnnouncement.body.label("body"),
        models.GeneralAnnouncement.priority.label("priority"), models.GeneralAnnouncement.published.label("published"),
        models.GeneralAnnouncement.created_at.label("created_at"), models.GeneralAnnouncement.updated_at.label("updated_at"),
        literal("Sports Department").label("event_name"), cast(null(), String(100)).label("event_slug"), literal("GENERAL").label("scope"),
    ).where(models.GeneralAnnouncement.published.is_(True))
    combined = union_all(event_feed, general_feed).subquery("published_announcements")
    query = select(combined)
    if scope != "ALL":
        query = query.where(combined.c.scope == scope)
    search = q.strip()
    if search:
        pattern = f"%{search}%"
        query = query.where(or_(combined.c.title.ilike(pattern), combined.c.body.ilike(pattern), combined.c.event_name.ilike(pattern)))
    if priority.strip():
        query = query.where(combined.c.priority == priority.strip().upper())
    if event_id is not None:
        query = query.where(combined.c.event_id == event_id)
    rows = db.execute(query.order_by(desc(combined.c.created_at), desc(combined.c.id), combined.c.scope).limit(limit).offset(offset)).mappings().all()
    return [dict(row) for row in rows]

# ----- Durable server-sent event feed -----
@app.get("/api/public/stream")
async def public_stream(request: Request, last_event_id: int = 0):
    """SSE change feed. Clients refetch authorised/public resources after each signal.

    A bounded connection avoids tying up a Vercel function indefinitely. The durable
    outbox makes reconnects safe; Last-Event-ID resumes missed changes.
    """
    header_cursor = request.headers.get("last-event-id")
    try:
        cursor = max(0, int(header_cursor or last_event_id))
    except ValueError:
        cursor = max(0, last_event_id)
    if not header_cursor and cursor == 0:
        with SessionLocal() as initial_db:
            latest = initial_db.scalar(select(models.PlatformEvent.id).order_by(desc(models.PlatformEvent.id)).limit(1))
            cursor = latest or 0

    async def events():
        nonlocal cursor
        deadline = asyncio.get_running_loop().time() + 25
        while asyncio.get_running_loop().time() < deadline:
            if await request.is_disconnected():
                break
            with SessionLocal() as db:
                event_ids = db.scalars(
                    select(models.PlatformEvent.id)
                    .where(models.PlatformEvent.id > cursor)
                    .order_by(models.PlatformEvent.id)
                    .limit(100)
                ).all()
            # Release the pooled connection before yielding to a potentially slow client.
            for event_id in event_ids:
                cursor = event_id
                payload = json.dumps({"refresh": True})
                yield f"id: {event_id}\nevent: change\ndata: {payload}\n\n"
            yield ": keep-alive\n\n"
            await asyncio.sleep(1.5)

    return StreamingResponse(events(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache, no-transform", "Connection": "keep-alive", "X-Accel-Buffering": "no",
    })

# ----- Admin overview and user management -----
@app.get("/api/admin/overview")
def admin_overview(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    events = db.scalars(
        select(models.Event)
        .options(selectinload(models.Event.sections), selectinload(models.Event.page_content))
        .order_by(models.Event.name)
    ).all()
    visible_events = [e for e in events if is_root(user) or assignments_for(user, e.id, db)]
    event_ids = [e.id for e in visible_events]
    matches = db.scalars(select(models.Match).where(models.Match.event_id.in_(event_ids))).all() if event_ids else []
    pending_matches = [m for m in matches if m.result_state == "SUBMITTED"]
    pending_performances = db.scalars(select(models.PerformanceResult).where(models.PerformanceResult.event_id.in_(event_ids), models.PerformanceResult.result_state == "SUBMITTED")).all() if event_ids else []
    activity_query = select(models.AuditLog).order_by(desc(models.AuditLog.created_at)).limit(12)
    if not is_root(user):
        activity_query = select(models.AuditLog).where(models.AuditLog.event_id.in_(event_ids)).order_by(desc(models.AuditLog.created_at)).limit(12) if event_ids else None
    recent_activity = db.scalars(activity_query).all() if activity_query is not None else []
    return {"event_count": len(visible_events), "upcoming_matches": sum(1 for m in matches if m.status == "UPCOMING"),
            "pending_results": len(pending_matches) + len(pending_performances), "published_announcements": db.query(models.Announcement).filter(models.Announcement.published.is_(True), models.Announcement.event_id.in_(event_ids)).count() if event_ids else 0,
            "events": [serialize_event(e, include_private=True) for e in visible_events],
            "recent_activity": [{"id": a.id, "action": a.action, "entity_type": a.entity_type, "entity_id": a.entity_id, "event_id": a.event_id, "created_at": a.created_at.isoformat()}
                                for a in recent_activity]}

@app.get("/api/admin/command-centre")
def command_centre(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    """Operational snapshot for the authorised events visible to this user."""
    events = db.scalars(select(models.Event).order_by(models.Event.name)).all()
    visible = [e for e in events if is_root(user) or assignments_for(user, e.id, db)]
    ids = [e.id for e in visible]
    matches = db.scalars(select(models.Match).where(models.Match.event_id.in_(ids)).order_by(models.Match.scheduled_at.asc().nulls_last()).limit(500)).all() if ids else []
    pending = [m for m in matches if m.result_state in {"SUBMITTED", "APPROVED"}]
    pending_performances = db.scalars(select(models.PerformanceResult).where(models.PerformanceResult.event_id.in_(ids), models.PerformanceResult.result_state.in_(["SUBMITTED", "APPROVED"])).order_by(models.PerformanceResult.created_at.desc()).limit(100)).all() if ids else []
    now = datetime.now(timezone.utc)
    conflicts = []
    by_venue: dict[tuple[str, str], list[models.Match]] = {}
    for match in matches:
        if match.scheduled_at and match.status not in {"CANCELLED", "COMPLETED"}:
            key = (match.venue.strip().casefold(), match.scheduled_at.isoformat()[:16])
            by_venue.setdefault(key, []).append(match)
    for (_, slot), rows in by_venue.items():
        if len(rows) > 1:
            conflicts.append({"venue": rows[0].venue, "slot": slot, "match_ids": [m.id for m in rows], "event_id": rows[0].event_id})
    upcoming = [m for m in matches if m.status in {"UPCOMING", "LIVE", "IN_PROGRESS"}]
    return {"events": [{"id": e.id, "name": e.name, "slug": e.slug, "published": e.published} for e in visible],
            "live_matches": [serialize_match(m) for m in matches if m.status in {"LIVE", "IN_PROGRESS"}],
            "upcoming_matches": [serialize_match(m) for m in upcoming[:50]],
            "pending_results": [serialize_match(m) for m in pending],
            "pending_performances": [serialize_performance(p) for p in pending_performances], "venue_conflicts": conflicts,
            "draft_announcements": sum(1 for a in db.scalars(select(models.Announcement).where(models.Announcement.event_id.in_(ids), models.Announcement.published.is_(False))).all()) if ids else 0,
            "generated_at": now.isoformat()}

@app.get("/api/admin/users")
def list_users(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_root(user)
    users = db.scalars(select(models.User).options(selectinload(models.User.assignments).selectinload(models.EventAssignment.event)).order_by(models.User.name)).all()
    return [serialize_user(u) for u in users]

@app.post("/api/admin/users")
def create_user(payload: UserIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_root(user)
    role = payload.department_role.upper() if payload.department_role else None
    if role and role not in DEPARTMENT_ROLES: raise HTTPException(422, "Invalid department role")
    if role == "CORE": raise HTTPException(403, "The first Core account is created through the secure bootstrap command")
    if role == "DEPUTY_CORE" and user.department_role != "CORE": raise HTTPException(403, "Only Core can appoint a Deputy Core")
    email = payload.email.lower().strip()
    if db.scalar(select(models.User).where(models.User.email == email)): raise HTTPException(409, "An account with this email already exists")
    created = models.User(name=payload.name, email=email, password_hash=hash_password(payload.password), department_role=role)
    db.add(created); db.flush(); log_action(db, user, "USER_CREATED", "USER", created.id, detail={"email": email, "role": role}); db.commit()
    return serialize_user(created)

@app.post("/api/admin/assignments")
def create_assignment(payload: AssignmentIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    role = payload.event_role.upper()
    if role not in DEPARTMENT_ROLES | EVENT_ROLES: raise HTTPException(422, "Invalid assignment role")
    if not is_root(user):
        require_event_permission(user, payload.event_id, "manage_event_team", db)
        if role != "EVENT_VOLUNTEER": raise HTTPException(403, "Event Heads can add event volunteers only")
    target = db.get(models.User, payload.user_id); event = db.get(models.Event, payload.event_id)
    if not target or not event: raise HTTPException(404, "User or event not found")
    if role in {"CORE", "DEPUTY_CORE"}: raise HTTPException(400, "Core roles are assigned outside event-level assignments")
    if role in DEPARTMENT_ROLES and target.department_role != role:
        raise HTTPException(400, "Set the matching department role on the user account first")
    existing = db.scalar(select(models.EventAssignment).where(models.EventAssignment.user_id == target.id, models.EventAssignment.event_id == event.id, models.EventAssignment.event_role == role))
    if existing: raise HTTPException(409, "This assignment already exists")
    permissions = payload.permissions if payload.permissions is not None else DEFAULT_PERMISSIONS[role]
    invalid_permissions = set(permissions) - ALLOWED_EVENT_PERMISSIONS
    if invalid_permissions: raise HTTPException(422, f"Unknown permissions: {', '.join(sorted(invalid_permissions))}")
    if not is_root(user):
        permissions = [p for p in permissions if p in {"view", "submit_results"}]
    if "view" not in permissions: raise HTTPException(422, "Every event assignment must include view access")
    assignment = models.EventAssignment(user_id=target.id, event_id=event.id, event_role=role, permissions=json.dumps(sorted(set(permissions))))
    db.add(assignment); db.flush(); log_action(db, user, "ASSIGNMENT_CREATED", "ASSIGNMENT", assignment.id, event.id, {"target_user": target.email, "role": role}); db.commit()
    return {"id": assignment.id, "user_id": target.id, "event_id": event.id, "event_role": role, "permissions": _json(assignment.permissions, [])}

@app.get("/api/admin/events/{event_id}/available-users")
def available_users(event_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    # The caller must be authorised to manage the selected event's team.
    require_event_permission(user, event_id, "manage_event_team", db)
    return [{"id": u.id, "name": u.name, "email": u.email, "department_role": u.department_role}
            for u in db.scalars(select(models.User).where(models.User.is_active.is_(True)).order_by(models.User.name)).all()]

@app.get("/api/admin/events/{event_id}/team")
def event_team(event_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "view", db)
    assignments = db.scalars(select(models.EventAssignment).options(selectinload(models.EventAssignment.user)).where(models.EventAssignment.event_id == event_id).order_by(models.EventAssignment.event_role, models.EventAssignment.id)).all()
    return [{"assignment_id": a.id, "user_id": a.user.id, "name": a.user.name, "email": a.user.email,
             "department_role": a.user.department_role, "event_role": a.event_role, "permissions": _json(a.permissions, [])} for a in assignments]

@app.patch("/api/admin/assignments/{assignment_id}")
def patch_assignment(assignment_id: int, payload: AssignmentPatch, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_root(user)
    assignment = db.get(models.EventAssignment, assignment_id)
    if not assignment: raise HTTPException(404, "Assignment not found")
    permissions = set(payload.permissions)
    invalid = permissions - ALLOWED_EVENT_PERMISSIONS
    if invalid: raise HTTPException(422, f"Unknown permissions: {', '.join(sorted(invalid))}")
    if "view" not in permissions: raise HTTPException(422, "Every event assignment must include view access")
    assignment.permissions = json.dumps(sorted(permissions))
    log_action(db, user, "ASSIGNMENT_PERMISSIONS_UPDATED", "ASSIGNMENT", assignment.id, assignment.event_id, {"permissions": sorted(permissions)})
    db.commit(); db.refresh(assignment)
    return {"id": assignment.id, "user_id": assignment.user_id, "event_id": assignment.event_id, "event_role": assignment.event_role, "permissions": _json(assignment.permissions, [])}

@app.delete("/api/admin/assignments/{assignment_id}")
def delete_assignment(assignment_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    assignment = db.get(models.EventAssignment, assignment_id)
    if not assignment: raise HTTPException(404, "Assignment not found")
    if not is_root(user):
        require_event_permission(user, assignment.event_id, "manage_event_team", db)
        if assignment.event_role != "EVENT_VOLUNTEER": raise HTTPException(403, "Event team leads can remove event volunteers only")
    log_action(db, user, "ASSIGNMENT_REMOVED", "ASSIGNMENT", assignment.id, assignment.event_id); db.delete(assignment); db.commit()
    return {"ok": True}

# ----- Event management and page builder -----
@app.post("/api/admin/events")
def create_event(payload: EventIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_root(user)
    category = payload.category.upper()
    if category not in CATEGORIES: raise HTTPException(422, "Category must be PHYSICAL_SPORT, ATHLETICS or CHESS")
    slug = slugify(payload.slug or payload.name)
    if not slug: raise HTTPException(422, "Event slug is invalid")
    if db.scalar(select(models.Event).where(models.Event.slug == slug)): raise HTTPException(409, "This event URL already exists")
    event = models.Event(slug=slug, name=payload.name, category=category, sport_type=payload.sport_type, tagline=payload.tagline,
                         description=payload.description, banner_url=payload.banner_url, accent=payload.accent, competition_mode=payload.competition_mode, published=payload.published,
                         status="PUBLISHED" if payload.published else "DRAFT", page_config=json.dumps(payload.page_config), scoring_config=json.dumps(payload.scoring_config))
    db.add(event); db.flush(); log_action(db, user, "EVENT_CREATED", "EVENT", event.id, event.id); db.commit(); db.refresh(event)
    return serialize_event(event, include_private=True)

@app.patch("/api/admin/events/{event_id}")
def patch_event(event_id: int, payload: EventPatch, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "edit_content", db)
    event = db.get(models.Event, event_id)
    if not event: raise HTTPException(404, "Event not found")
    changes = {field: value for field, value in payload.model_dump(exclude_unset=True).items() if value is not None}
    next_mode = changes.get("competition_mode", event.competition_mode or "OPEN")
    if next_mode not in COMPETITION_MODES:
        raise HTTPException(422, "Competition format must be INTER_HOUSE or OPEN")
    if next_mode == "INTER_HOUSE":
        existing_matches = db.scalars(select(models.Match).where(models.Match.event_id == event_id)).all()
        invalid = [m.id for m in existing_matches if not (canonical_house_name(m.participant_a_house) or canonical_house_name(m.participant_a)) or not (canonical_house_name(m.participant_b_house) or canonical_house_name(m.participant_b)) or (canonical_house_name(m.participant_a_house) or canonical_house_name(m.participant_a)) == (canonical_house_name(m.participant_b_house) or canonical_house_name(m.participant_b))]
        if invalid:
            raise HTTPException(409, detail=f"Add two different official house affiliations to fixtures {invalid} before switching this event to Inter-house.")
    for key, value in changes.items():
        if key == "competition_mode" and value not in COMPETITION_MODES:
            raise HTTPException(422, "Invalid competition format")
        if key == "published":
            event.published = bool(value)
            event.status = "PUBLISHED" if value else "DRAFT"
        else:
            setattr(event, key, json.dumps(value) if key in {"page_config", "scoring_config"} else value)
    log_action(db, user, "EVENT_UPDATED", "EVENT", event.id, event.id, {"fields": list(changes.keys())}); db.commit(); db.refresh(event)
    return serialize_event(event, include_private=True)

@app.post("/api/admin/events/{event_id}/sections")
def create_section(event_id: int, payload: SectionIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "manage_sections", db)
    section = models.CustomSection(event_id=event_id, **payload.model_dump())
    db.add(section); db.flush(); log_action(db, user, "SECTION_CREATED", "SECTION", section.id, event_id); db.commit()
    return {"id": section.id, **payload.model_dump()}

@app.patch("/api/admin/sections/{section_id}")
def patch_section(section_id: int, payload: SectionPatch, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    section = db.get(models.CustomSection, section_id)
    if not section: raise HTTPException(404, "Section not found")
    require_event_permission(user, section.event_id, "manage_sections", db)
    changes = {key: value for key, value in payload.model_dump(exclude_unset=True).items() if value is not None}
    if not changes:
        raise HTTPException(422, "Provide at least one custom section field to update")
    for key, value in changes.items(): setattr(section, key, value)
    log_action(db, user, "SECTION_UPDATED", "SECTION", section.id, section.event_id, {"fields": list(changes)}); db.commit(); db.refresh(section)
    return {"id": section.id, "title": section.title, "section_type": section.section_type, "content": section.content, "sort_order": section.sort_order, "visible": section.visible}

@app.delete("/api/admin/sections/{section_id}")
def delete_section(section_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    section = db.get(models.CustomSection, section_id)
    if not section: raise HTTPException(404, "Section not found")
    require_event_permission(user, section.event_id, "manage_sections", db)
    log_action(db, user, "SECTION_DELETED", "SECTION", section.id, section.event_id); db.delete(section); db.commit()
    return {"ok": True}

# ----- Structured event page content -----
@app.post("/api/admin/events/{event_id}/page-content")
def create_page_content(event_id: int, payload: PageContentIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "manage_sections", db)
    kind = payload.kind
    try:
        metadata = validate_page_content_metadata(kind, payload.metadata)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    data = payload.model_dump(); data.pop("metadata"); data["kind"] = kind
    item = models.EventPageContent(event_id=event_id, metadata_json=json.dumps(metadata), **data)
    db.add(item)
    db.flush(); log_action(db, user, "PAGE_CONTENT_CREATED", kind, item.id, event_id); db.commit(); db.refresh(item)
    return serialize_page_content(item)

@app.patch("/api/admin/page-content/{content_id}")
def patch_page_content(content_id: int, payload: PageContentPatch, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    item = db.get(models.EventPageContent, content_id)
    if not item: raise HTTPException(404, "Event page content not found")
    require_event_permission(user, item.event_id, "manage_sections", db)
    changes = payload.model_dump(exclude_unset=True)
    if "metadata" in changes and changes["metadata"] is None:
        changes["metadata"] = {}
    changes = {key: value for key, value in changes.items() if value is not None or key == "metadata"}
    if not changes:
        raise HTTPException(422, "Provide at least one event page field to update")
    content_changes = set(changes) - {"visible"}
    if item.visible and content_changes:
        raise HTTPException(409, "Hide this entry from the public page before editing it")
    if changes.get("visible") is True and content_changes:
        raise HTTPException(409, "Save draft changes before showing this entry on the public page")
    if item.kind == "GALLERY" and changes.get("url") == "":
        raise HTTPException(422, "Gallery entries need an image URL")
    if "metadata" in changes:
        changes["metadata"] = changes["metadata"] or {}
        try:
            changes["metadata"] = validate_page_content_metadata(item.kind, changes["metadata"])
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
    for key, value in changes.items(): setattr(item, "metadata_json" if key == "metadata" else key, json.dumps(value) if key == "metadata" else value)
    if "visible" in changes:
        event = db.get(models.Event, item.event_id)
        cfg = _json(event.page_config, {})
        modules = list(dict.fromkeys(cfg.get("modules", [])))
        if item.visible and item.kind not in modules:
            modules.append(item.kind)
        elif not item.visible:
            other_visible = db.scalar(select(models.EventPageContent.id).where(
                models.EventPageContent.event_id == item.event_id,
                models.EventPageContent.kind == item.kind,
                models.EventPageContent.visible.is_(True),
                models.EventPageContent.id != item.id,
            ).limit(1))
            if other_visible is None:
                modules = [module for module in modules if module != item.kind]
        cfg["modules"] = modules
        event.page_config = json.dumps(cfg)
    log_action(db, user, "PAGE_CONTENT_UPDATED", item.kind, item.id, item.event_id, {"fields": list(changes)})
    db.commit(); db.refresh(item); return serialize_page_content(item)

@app.delete("/api/admin/page-content/{content_id}")
def delete_page_content(content_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    item = db.get(models.EventPageContent, content_id)
    if not item: raise HTTPException(404, "Event page content not found")
    require_event_permission(user, item.event_id, "manage_sections", db)
    if item.visible:
        event = db.get(models.Event, item.event_id)
        cfg = _json(event.page_config, {})
        other_visible = db.scalar(select(models.EventPageContent.id).where(
            models.EventPageContent.event_id == item.event_id,
            models.EventPageContent.kind == item.kind,
            models.EventPageContent.visible.is_(True),
            models.EventPageContent.id != item.id,
        ).limit(1))
        if other_visible is None:
            cfg["modules"] = [module for module in cfg.get("modules", []) if module != item.kind]
            event.page_config = json.dumps(cfg)
    log_action(db, user, "PAGE_CONTENT_DELETED", item.kind, item.id, item.event_id); db.delete(item); db.commit(); return {"ok": True}

# ----- Fixture and result management -----
class RoundRobinIn(BaseModel):
    participants: list[str] | None = Field(default=None, min_length=2, max_length=64)
    group_name: str = "Overall"
    round_name: str = "Group stage"
    venue: str = Field(min_length=2, max_length=180)
    first_match_at: datetime
    interval_minutes: int = Field(default=60, ge=5, le=1440)
    replace_drafts: bool = False

class KnockoutIn(BaseModel):
    participants: list[str] = Field(min_length=2, max_length=64)
    round_name: str = "Round of"
    venue: str = "To be announced"
    first_match_at: datetime | None = None
    interval_minutes: int = Field(default=60, ge=5, le=1440)

@app.post("/api/admin/events/{event_id}/generate/single-elimination")
def generate_single_elimination(event_id: int, payload: KnockoutIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "manage_fixtures", db)
    event = db.get(models.Event, event_id)
    if not event: raise HTTPException(404, "Event not found")
    participants = [p.strip() for p in payload.participants if p and p.strip()]
    if len(participants) != len(set(p.casefold() for p in participants)): raise HTTPException(422, "Participant names must be unique")
    if event.competition_mode == "INTER_HOUSE":
        participants = [canonical_house_name(p) for p in participants]
        if any(not p for p in participants): raise HTTPException(422, "Inter-house fixtures must use official house names")
    if len(participants) & (len(participants) - 1): raise HTTPException(422, "Single-elimination generation currently requires a power-of-two field (2, 4, 8, 16, 32 or 64). Configure byes manually for other field sizes.")
    existing = db.scalars(select(models.Match).where(models.Match.event_id == event_id)).all()
    if existing: raise HTTPException(409, "Fixtures already exist for this event. Remove or archive them before generating a knockout bracket.")
    total = len(participants) - 1; rounds = (len(participants)).bit_length() - 1
    bracket: list[list[models.Match]] = []
    for r in range(rounds):
        count = len(participants) // (2 ** (r + 1))
        stage = f"Round of {len(participants) // (2 ** r)}"
        matches = []
        for i in range(count):
            if r == 0:
                a, b = participants[i * 2], participants[i * 2 + 1]
            else:
                a, b = "TBD", "TBD"
            scheduled = payload.first_match_at + __import__("datetime").timedelta(minutes=payload.interval_minutes * sum(len(x) for x in bracket) + i) if payload.first_match_at else None
            match = models.Match(event_id=event_id, title=f"{a} vs {b}", round_name=stage, participant_a=a, participant_b=b, participant_a_house=a if event.competition_mode == "INTER_HOUSE" and a != "TBD" else "", participant_b_house=b if event.competition_mode == "INTER_HOUSE" and b != "TBD" else "", venue=payload.venue, scheduled_at=scheduled, status="UPCOMING")
            db.add(match); matches.append(match)
        db.flush(); bracket.append(matches)
    for r in range(rounds - 1):
        for i, match in enumerate(bracket[r]):
            target = bracket[r + 1][i // 2]
            match.next_match_id = target.id; match.next_slot = "A" if i % 2 == 0 else "B"
    log_action(db, user, "KNOCKOUT_BRACKET_GENERATED", "EVENT", event_id, event_id, {"participants": participants, "matches": total})
    db.commit()
    return {"created": total, "rounds": rounds, "matches": [serialize_match(m) for group in bracket for m in group]}

@app.post("/api/admin/events/{event_id}/generate/round-robin")
def generate_round_robin(event_id: int, payload: RoundRobinIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    """Generate a single round-robin: every pair meets exactly once."""
    require_event_permission(user, event_id, "manage_fixtures", db)
    event = db.get(models.Event, event_id)
    if not event:
        raise HTTPException(404, "Event not found")
    if not payload.venue.strip():
        raise HTTPException(422, "Enter a valid venue name.")

    if event.competition_mode == "INTER_HOUSE":
        config = json.loads(event.page_config or "{}")
        groups = config.get("house_groups", [])
        selected = next((g for g in groups if str(g.get("name", "")).casefold() == payload.group_name.strip().casefold()), None)
        if selected is None:
            available = [str(g.get("name", "")) for g in groups]
            raise HTTPException(422, detail={"message": "Select a configured group. Its houses are loaded automatically.", "available_groups": available})
        raw_houses = selected.get("houses", [])
        participants = [canonical_house_name(str(h)) for h in raw_houses]
        if any(not house for house in participants):
            raise HTTPException(422, f"{payload.group_name} contains an unrecognised house. Correct the group assignments before generating fixtures.")
        participants = [house for house in participants if house]
        if len(participants) < 2:
            raise HTTPException(422, f"{payload.group_name} needs at least two assigned houses before fixtures can be generated.")
        if len({house.casefold() for house in participants}) != len(participants):
            raise HTTPException(422, f"{payload.group_name} contains duplicate house assignments.")
    else:
        participants = [p.strip() for p in (payload.participants or []) if p and p.strip()]
        if len(participants) < 2:
            raise HTTPException(422, "Add at least two teams or participants.")

    if len(participants) != len(set(p.casefold() for p in participants)):
        raise HTTPException(422, "Participant names must be unique.")

    existing = db.scalars(select(models.Match).where(
        models.Match.event_id == event_id,
        models.Match.group_name == payload.group_name
    )).all()
    if any(row.result_state != "NONE" for row in existing):
        raise HTTPException(409, "This group already has submitted or published results. Existing tournament records cannot be replaced.")
    drafts = [row for row in existing if row.result_state == "NONE"]
    if drafts and not payload.replace_drafts:
        raise HTTPException(409, detail={
            "message": f"{len(drafts)} draft fixtures already exist in {payload.group_name}. Confirm replacement to regenerate this group.",
            "draft_count": len(drafts),
            "requires_replace_confirmation": True,
        })
    for row in drafts:
        db.delete(row)
    db.flush()

    # One-pass circle method: every pair appears exactly once.
    rotation = participants[:] + ([None] if len(participants) % 2 else [])
    n = len(rotation)
    rounds = n - 1
    created = []
    for round_index in range(rounds):
        for pair_index in range(n // 2):
            a, b = rotation[pair_index], rotation[n - 1 - pair_index]
            if a is None or b is None:
                continue
            scheduled = payload.first_match_at + __import__("datetime").timedelta(minutes=payload.interval_minutes * len(created))
            match = models.Match(
                event_id=event_id, title=f"{a} vs {b}",
                round_name=f"{payload.round_name} {round_index + 1}",
                group_name=payload.group_name, participant_a=a, participant_b=b,
                participant_a_house=a if event.competition_mode == "INTER_HOUSE" else "",
                participant_b_house=b if event.competition_mode == "INTER_HOUSE" else "",
                venue=payload.venue.strip(), scheduled_at=scheduled, status="UPCOMING",
            )
            db.add(match)
            created.append(match)
        rotation = [rotation[0], rotation[-1], *rotation[1:-1]]

    expected = len(participants) * (len(participants) - 1) // 2
    if len(created) != expected:
        raise HTTPException(500, "Fixture generation did not produce the expected number of unique pairings.")
    log_action(db, user, "SINGLE_ROUND_ROBIN_GENERATED", "EVENT", event_id, event_id, {
        "group": payload.group_name, "fixtures_created": len(created),
        "participants": participants, "venue": payload.venue,
        "first_match_at": payload.first_match_at.isoformat(),
        "interval_minutes": payload.interval_minutes,
    })
    db.commit()
    return {"created": len(created), "rounds": rounds, "group_name": payload.group_name,
            "participants": participants, "matches": [serialize_match(m) for m in created]}

@app.get("/api/admin/events/{event_id}/matches")
def admin_matches(
    event_id: int,
    limit: int = Query(default=100, ge=1, le=250),
    offset: int = Query(default=0, ge=0, le=100000),
    q: str = Query(default="", max_length=100),
    status_filter: str = Query(default="", alias="status", max_length=30),
    result_state: str = Query(default="", max_length=30),
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    require_event_permission(user, event_id, "view", db)
    query = select(models.Match).where(models.Match.event_id == event_id)
    search = q.strip()
    if search:
        pattern = f"%{search}%"
        query = query.where(or_(models.Match.title.ilike(pattern), models.Match.round_name.ilike(pattern), models.Match.group_name.ilike(pattern), models.Match.category_name.ilike(pattern), models.Match.participant_a.ilike(pattern), models.Match.participant_b.ilike(pattern), models.Match.venue.ilike(pattern)))
    if status_filter.strip():
        query = query.where(models.Match.status == status_filter.strip().upper())
    if result_state.strip():
        query = query.where(models.Match.result_state == result_state.strip().upper())
    rows = db.scalars(query.order_by(models.Match.scheduled_at.asc().nulls_last(), models.Match.id.desc()).limit(limit).offset(offset)).all()
    return [serialize_match(m) for m in rows]

@app.post("/api/admin/events/{event_id}/matches")
def create_match(event_id: int, payload: MatchIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "manage_fixtures", db)
    event = db.get(models.Event, event_id)
    if not event:
        raise HTTPException(404, "Event not found")
    data = payload.model_dump()
    if data.get("status") == "IN_PROGRESS":
        data["status"] = "LIVE"
    data["group_name"] = (data.get("group_name") or "").strip()[:80]
    if (event.competition_mode or "OPEN") == "INTER_HOUSE":
        house_a = canonical_house_name(data.get("participant_a_house")) or canonical_house_name(data["participant_a"])
        house_b = canonical_house_name(data.get("participant_b_house")) or canonical_house_name(data["participant_b"])
        if not house_a or not house_b:
            raise HTTPException(422, detail={"message": "Select an official house affiliation for both participants in an inter-house fixture.", "houses": HOUSE_NAMES})
        if house_a == house_b:
            raise HTTPException(422, "An inter-house fixture must be between two different houses")
        data["participant_a"] = house_a
        data["participant_b"] = house_b
    else:
        house_a = canonical_house_name(data.get("participant_a_house"))
        house_b = canonical_house_name(data.get("participant_b_house"))
        if (data.get("participant_a_house") and not house_a) or (data.get("participant_b_house") and not house_b):
            raise HTTPException(422, "House affiliations must use the official house list")
    data["participant_a_house"] = house_a or ""
    data["participant_b_house"] = house_b or ""
    match = models.Match(event_id=event_id, **data)
    db.add(match); db.flush(); log_action(db, user, "MATCH_CREATED", "MATCH", match.id, event_id); db.commit(); db.refresh(match)
    return serialize_match(match)

@app.patch("/api/admin/matches/{match_id}")
def patch_match(match_id: int, payload: MatchPatch, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    match = db.get(models.Match, match_id)
    if not match: raise HTTPException(404, "Match not found")
    require_event_permission(user, match.event_id, "manage_fixtures", db)
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("status") == "IN_PROGRESS":
        changes["status"] = "LIVE"
    if "group_name" in changes: changes["group_name"] = (changes["group_name"] or "").strip()[:80]
    event = db.get(models.Event, match.event_id)
    if event:
        next_a = changes.get("participant_a", match.participant_a)
        next_b = changes.get("participant_b", match.participant_b)
        raw_house_a = changes.get("participant_a_house", match.participant_a_house)
        raw_house_b = changes.get("participant_b_house", match.participant_b_house)
        # Legacy fixtures sometimes stored the house in participant_a/b. Keep
        # that compatibility only when no explicit affiliation exists.
        house_a = canonical_house_name(raw_house_a) or (canonical_house_name(next_a) if not raw_house_a else None)
        house_b = canonical_house_name(raw_house_b) or (canonical_house_name(next_b) if not raw_house_b else None)
        if (event.competition_mode or "OPEN") == "INTER_HOUSE":
            if not house_a or not house_b:
                raise HTTPException(422, detail={"message": "Select official house affiliations for both sides of an inter-house fixture.", "houses": HOUSE_NAMES})
            if house_a == house_b:
                raise HTTPException(422, "An inter-house fixture must be between two different houses")
            # Persist canonical spellings if the fixture is inter-house.
            changes["participant_a_house"] = house_a
            changes["participant_b_house"] = house_b
            changes["participant_a"] = house_a
            changes["participant_b"] = house_b
        else:
            if (raw_house_a and not house_a) or (raw_house_b and not house_b):
                raise HTTPException(422, "House affiliations must use the official house list")
            # In Open events, only change affiliations when the caller included
            # those fields. Explicit empty values clear an optional affiliation.
            if "participant_a_house" in changes: changes["participant_a_house"] = house_a or ""
            if "participant_b_house" in changes: changes["participant_b_house"] = house_b or ""
    if changes.get("status") is not None and match.result_state in {"SUBMITTED", "APPROVED", "PUBLISHED"}:
        raise HTTPException(status_code=409, detail="Fixture status is locked while a result is under review or published")
    for key, value in changes.items(): setattr(match, key, value)
    log_action(db, user, "MATCH_UPDATED", "MATCH", match.id, match.event_id, {"fields": list(changes)}); db.commit(); db.refresh(match)
    return serialize_match(match)

@app.delete("/api/admin/matches/{match_id}")
def delete_match(match_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    match = db.get(models.Match, match_id)
    if not match: raise HTTPException(404, "Match not found")
    require_event_permission(user, match.event_id, "manage_fixtures", db)
    log_action(db, user, "MATCH_DELETED", "MATCH", match.id, match.event_id); db.delete(match); db.commit()
    return {"ok": True}

@app.post("/api/admin/matches/{match_id}/submit-result")
def submit_result(match_id: int, payload: ResultIn, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    match = db.get(models.Match, match_id)
    if not match: raise HTTPException(404, "Match not found")
    require_event_permission(user, match.event_id, "submit_results", db)
    if idempotency_key:
        if len(idempotency_key) > 120 or len(idempotency_key.strip()) < 8: raise HTTPException(422, "Idempotency-Key must be 8 to 120 characters")
        scope = f"submit-result:{match_id}:user:{user.id}"
        previous = db.scalar(select(models.IdempotencyRecord).where(models.IdempotencyRecord.scope == scope, models.IdempotencyRecord.key == idempotency_key))
        if previous: return _json(previous.response_json, {})
    if match.result_state in {"SUBMITTED", "APPROVED", "PUBLISHED"}:
        raise HTTPException(409, "This match already has a result in the review workflow. Refresh before submitting another result.")
    event = db.get(models.Event, match.event_id)
    winner = payload.winner.strip()
    if event and (event.competition_mode or "OPEN") == "INTER_HOUSE":
        if winner:
            canonical_winner = canonical_house_name(winner)
            side_a_house = canonical_house_name(match.participant_a_house) or canonical_house_name(match.participant_a)
            side_b_house = canonical_house_name(match.participant_b_house) or canonical_house_name(match.participant_b)
            if winner == match.participant_a or canonical_winner == side_a_house:
                winner = match.participant_a
            elif winner == match.participant_b or canonical_winner == side_b_house:
                winner = match.participant_b
            else:
                raise HTTPException(422, "Winner must match one of the fixture participants or their house, or be left blank for a draw")
    elif winner and winner not in {match.participant_a, match.participant_b}:
        raise HTTPException(422, "Winner must match one of the fixture participants, or be left blank for a draw")
    match.score = json.dumps(payload.score); match.result_summary = payload.result_summary; match.winner = winner
    match.result_state = "SUBMITTED"; match.submitted_by = user.id; match.approved_by = None
    match.status = "RESULT_SUBMITTED"
    log_action(db, user, "RESULT_SUBMITTED", "MATCH", match.id, match.event_id, {"winner": payload.winner})
    response = serialize_match(match)
    if idempotency_key:
        db.add(models.IdempotencyRecord(scope=f"submit-result:{match_id}:user:{user.id}", key=idempotency_key, response_json=json.dumps(response)))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if idempotency_key:
            previous = db.scalar(select(models.IdempotencyRecord).where(models.IdempotencyRecord.scope == f"submit-result:{match_id}:user:{user.id}", models.IdempotencyRecord.key == idempotency_key))
            if previous: return _json(previous.response_json, {})
        raise HTTPException(409, "A duplicate submission was detected. Refresh the match before continuing.")
    db.refresh(match)
    return serialize_match(match)

@app.post("/api/admin/matches/{match_id}/approve-result")
def approve_result(match_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    match = db.get(models.Match, match_id)
    if not match: raise HTTPException(404, "Match not found")
    require_event_permission(user, match.event_id, "approve_results", db)
    if match.result_state != "SUBMITTED": raise HTTPException(409, "Only submitted results can be approved")
    if match.submitted_by == user.id and not is_root(user): raise HTTPException(403, "A different authorised reviewer must approve this result")
    match.result_state = "APPROVED"; match.approved_by = user.id
    log_action(db, user, "RESULT_APPROVED", "MATCH", match.id, match.event_id); db.commit(); db.refresh(match)
    return serialize_match(match)

@app.post("/api/admin/matches/{match_id}/publish-result")
def publish_result(match_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    match = db.get(models.Match, match_id)
    if not match: raise HTTPException(404, "Match not found")
    require_event_permission(user, match.event_id, "publish", db)
    if match.result_state != "APPROVED": raise HTTPException(409, "A result must be approved before publication")
    if match.next_match_id and not match.winner:
        raise HTTPException(422, "A knockout match must have a winner before it can be published")
    match.result_state = "PUBLISHED"; match.status = "COMPLETED"
    if match.next_match_id and match.next_slot in {"A", "B"}:
        next_match = db.get(models.Match, match.next_match_id)
        if next_match and match.winner:
            if match.next_slot == "A":
                next_match.participant_a = match.winner
                next_match.participant_a_house = match.winner if (db.get(models.Event, match.event_id).competition_mode == "INTER_HOUSE") else ""
            else:
                next_match.participant_b = match.winner
                next_match.participant_b_house = match.winner if (db.get(models.Event, match.event_id).competition_mode == "INTER_HOUSE") else ""
            next_match.title = f"{next_match.participant_a} vs {next_match.participant_b}"
            log_action(db, user, "BRACKET_ADVANCED", "MATCH", next_match.id, next_match.event_id, {"source_match_id": match.id, "winner": match.winner})
    log_action(db, user, "RESULT_PUBLISHED", "MATCH", match.id, match.event_id); db.commit(); db.refresh(match)
    return serialize_match(match)

@app.post("/api/admin/matches/{match_id}/reject-result")
def reject_result(match_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    match = db.get(models.Match, match_id)
    if not match: raise HTTPException(404, "Match not found")
    require_event_permission(user, match.event_id, "approve_results", db)
    if match.result_state != "SUBMITTED": raise HTTPException(409, "Only submitted results can be rejected")
    match.result_state = "REJECTED"; match.status = "UPCOMING"
    log_action(db, user, "RESULT_REJECTED", "MATCH", match.id, match.event_id); db.commit(); db.refresh(match)
    return serialize_match(match)

# ----- Athletics and performance result management -----
@app.get("/api/admin/events/{event_id}/performances")
def admin_performances(event_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "view", db)
    rows = db.scalars(select(models.PerformanceResult).where(models.PerformanceResult.event_id == event_id).order_by(models.PerformanceResult.category_name, desc(models.PerformanceResult.created_at))).all()
    return [serialize_performance(p) for p in rows]

@app.post("/api/admin/events/{event_id}/performances")
def submit_performance(event_id: int, payload: PerformanceIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "submit_results", db)
    event = db.get(models.Event, event_id)
    if not event:
        raise HTTPException(404, "Event not found")
    house_name = canonical_house_name(payload.house_name)
    if payload.house_name.strip() and not house_name:
        raise HTTPException(422, detail={"message": "Select a valid official house.", "houses": HOUSE_NAMES})
    if (event.competition_mode or "OPEN") == "INTER_HOUSE" and not house_name:
        raise HTTPException(422, "A house must be selected for performances in an inter-house event")
    direction = payload.direction.upper()
    if direction not in {"ASC", "DESC"}: raise HTTPException(422, "Direction must be ASC (lower is better) or DESC (higher is better)")
    prior = db.scalar(select(models.PerformanceResult).where(models.PerformanceResult.event_id == event_id, models.PerformanceResult.category_name == payload.category_name).limit(1))
    if prior and (prior.direction != direction or prior.performance_unit != payload.performance_unit or prior.performance_label != payload.performance_label):
        raise HTTPException(409, "All entries in a performance category must use the same label, unit and ranking direction")
    performance_data = payload.model_dump(exclude={"direction", "house_name"})
    performance = models.PerformanceResult(event_id=event_id, submitted_by=user.id, direction=direction, house_name=house_name or "", **performance_data)
    db.add(performance); db.flush(); log_action(db, user, "PERFORMANCE_SUBMITTED", "PERFORMANCE", performance.id, event_id, {"category": payload.category_name, "participant": payload.participant_name}); db.commit(); db.refresh(performance)
    return serialize_performance(performance)

@app.post("/api/admin/performances/{performance_id}/approve")
def approve_performance(performance_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    performance = db.get(models.PerformanceResult, performance_id)
    if not performance: raise HTTPException(404, "Performance result not found")
    require_event_permission(user, performance.event_id, "approve_results", db)
    if performance.result_state != "SUBMITTED": raise HTTPException(409, "Only submitted performances can be approved")
    if performance.submitted_by == user.id and not is_root(user): raise HTTPException(403, "A different authorised reviewer must approve this result")
    performance.result_state = "APPROVED"; performance.approved_by = user.id
    log_action(db, user, "PERFORMANCE_APPROVED", "PERFORMANCE", performance.id, performance.event_id); db.commit(); db.refresh(performance)
    return serialize_performance(performance)

@app.post("/api/admin/performances/{performance_id}/publish")
def publish_performance(performance_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    performance = db.get(models.PerformanceResult, performance_id)
    if not performance: raise HTTPException(404, "Performance result not found")
    require_event_permission(user, performance.event_id, "publish", db)
    if performance.result_state != "APPROVED": raise HTTPException(409, "A performance result must be approved before publication")
    performance.result_state = "PUBLISHED"
    log_action(db, user, "PERFORMANCE_PUBLISHED", "PERFORMANCE", performance.id, performance.event_id); db.commit(); db.refresh(performance)
    return serialize_performance(performance)

@app.post("/api/admin/performances/{performance_id}/reject")
def reject_performance(performance_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    performance = db.get(models.PerformanceResult, performance_id)
    if not performance: raise HTTPException(404, "Performance result not found")
    require_event_permission(user, performance.event_id, "approve_results", db)
    if performance.result_state != "SUBMITTED": raise HTTPException(409, "Only submitted performances can be rejected")
    if performance.submitted_by == user.id and not is_root(user): raise HTTPException(403, "A different authorised reviewer must review this result")
    performance.result_state = "REJECTED"
    log_action(db, user, "PERFORMANCE_REJECTED", "PERFORMANCE", performance.id, performance.event_id); db.commit(); db.refresh(performance)
    return serialize_performance(performance)

# ----- Announcements and audit -----
@app.get("/api/admin/events/{event_id}/announcements")
def admin_announcements(
    event_id: int,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    q: str = Query(default="", max_length=100),
    status_filter: str = Query(default="", alias="status", max_length=20),
    priority: str = Query(default="", max_length=20),
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    require_event_permission(user, event_id, "view", db)
    query = select(models.Announcement).where(models.Announcement.event_id == event_id)
    search = q.strip()
    if search:
        pattern = f"%{search}%"
        query = query.where(or_(models.Announcement.title.ilike(pattern), models.Announcement.body.ilike(pattern)))
    if status_filter.strip().lower() == "published":
        query = query.where(models.Announcement.published.is_(True))
    elif status_filter.strip().lower() == "draft":
        query = query.where(models.Announcement.published.is_(False))
    if priority.strip():
        query = query.where(models.Announcement.priority == priority.strip().upper())
    rows = db.scalars(query.order_by(desc(models.Announcement.created_at), desc(models.Announcement.id)).limit(limit).offset(offset)).all()
    return [serialize_announcement(a) for a in rows]

@app.post("/api/admin/events/{event_id}/announcements")
def create_announcement(event_id: int, payload: AnnouncementIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "manage_announcements", db)
    announcement = models.Announcement(event_id=event_id, created_by=user.id, **payload.model_dump(), published=False)
    db.add(announcement); db.flush(); log_action(db, user, "ANNOUNCEMENT_CREATED", "ANNOUNCEMENT", announcement.id, event_id); db.commit(); db.refresh(announcement)
    return serialize_announcement(announcement)

@app.patch("/api/admin/announcements/{announcement_id}")
def update_announcement(announcement_id: int, payload: AnnouncementPatch, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    announcement = db.get(models.Announcement, announcement_id)
    if not announcement: raise HTTPException(404, "Announcement not found")
    require_event_permission(user, announcement.event_id, "manage_announcements", db)
    if announcement.published:
        raise HTTPException(409, "Withdraw this announcement before editing it")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, "Provide at least one announcement field to update")
    for field, value in changes.items():
        if value is not None:
            setattr(announcement, field, value)
    log_action(db, user, "ANNOUNCEMENT_UPDATED", "ANNOUNCEMENT", announcement.id, announcement.event_id, {"fields": sorted(changes)})
    db.commit(); db.refresh(announcement)
    return serialize_announcement(announcement)

@app.patch("/api/admin/announcements/{announcement_id}/publish")
def publish_announcement(announcement_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    announcement = db.get(models.Announcement, announcement_id)
    if not announcement: raise HTTPException(404, "Announcement not found")
    require_event_permission(user, announcement.event_id, "publish", db)
    announcement.published = True
    log_action(db, user, "ANNOUNCEMENT_PUBLISHED", "ANNOUNCEMENT", announcement.id, announcement.event_id); db.commit()
    return serialize_announcement(announcement)

@app.patch("/api/admin/announcements/{announcement_id}/unpublish")
def unpublish_announcement(announcement_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    announcement = db.get(models.Announcement, announcement_id)
    if not announcement: raise HTTPException(404, "Announcement not found")
    require_event_permission(user, announcement.event_id, "publish", db)
    if not announcement.published:
        return serialize_announcement(announcement)
    announcement.published = False
    log_action(db, user, "ANNOUNCEMENT_WITHDRAWN", "ANNOUNCEMENT", announcement.id, announcement.event_id); db.commit(); db.refresh(announcement)
    return serialize_announcement(announcement)

@app.delete("/api/admin/announcements/{announcement_id}", status_code=204)
def delete_announcement(announcement_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    announcement = db.get(models.Announcement, announcement_id)
    if not announcement: raise HTTPException(404, "Announcement not found")
    require_event_permission(user, announcement.event_id, "manage_announcements", db)
    if announcement.published:
        raise HTTPException(409, "Withdraw this announcement before deleting it")
    log_action(db, user, "ANNOUNCEMENT_DELETED", "ANNOUNCEMENT", announcement.id, announcement.event_id)
    db.delete(announcement); db.commit()

@app.get("/api/admin/general-announcements")
def admin_general_announcements(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    q: str = Query(default="", max_length=100),
    status_filter: str = Query(default="", alias="status", max_length=20),
    priority: str = Query(default="", max_length=20),
    user: models.User = Depends(current_user),
    db: Session = Depends(get_db),
):
    require_department_publisher(user)
    query = select(models.GeneralAnnouncement)
    search = q.strip()
    if search:
        pattern = f"%{search}%"
        query = query.where(or_(models.GeneralAnnouncement.title.ilike(pattern), models.GeneralAnnouncement.body.ilike(pattern)))
    if status_filter.strip().lower() == "published":
        query = query.where(models.GeneralAnnouncement.published.is_(True))
    elif status_filter.strip().lower() == "draft":
        query = query.where(models.GeneralAnnouncement.published.is_(False))
    if priority.strip():
        query = query.where(models.GeneralAnnouncement.priority == priority.strip().upper())
    rows = db.scalars(query.order_by(desc(models.GeneralAnnouncement.created_at), desc(models.GeneralAnnouncement.id)).limit(limit).offset(offset)).all()
    return [serialize_general_announcement(item) for item in rows]

@app.post("/api/admin/general-announcements")
def create_general_announcement(payload: AnnouncementIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_department_publisher(user)
    item = models.GeneralAnnouncement(created_by=user.id, **payload.model_dump(), published=False)
    db.add(item); db.flush(); log_action(db, user, "GENERAL_ANNOUNCEMENT_CREATED", "GENERAL_ANNOUNCEMENT", item.id)
    db.commit(); db.refresh(item)
    return serialize_general_announcement(item)

@app.patch("/api/admin/general-announcements/{announcement_id}")
def update_general_announcement(announcement_id: int, payload: AnnouncementPatch, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_department_publisher(user)
    item = db.get(models.GeneralAnnouncement, announcement_id)
    if not item: raise HTTPException(404, "General announcement not found")
    if item.published: raise HTTPException(409, "Withdraw this announcement before editing it")
    changes = payload.model_dump(exclude_unset=True)
    if not changes: raise HTTPException(422, "Provide at least one announcement field to update")
    for field, value in changes.items():
        if value is not None: setattr(item, field, value)
    log_action(db, user, "GENERAL_ANNOUNCEMENT_UPDATED", "GENERAL_ANNOUNCEMENT", item.id, detail={"fields": sorted(changes)})
    db.commit(); db.refresh(item)
    return serialize_general_announcement(item)

@app.patch("/api/admin/general-announcements/{announcement_id}/publish")
def publish_general_announcement(announcement_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_department_publisher(user)
    item = db.get(models.GeneralAnnouncement, announcement_id)
    if not item: raise HTTPException(404, "General announcement not found")
    item.published = True
    log_action(db, user, "GENERAL_ANNOUNCEMENT_PUBLISHED", "GENERAL_ANNOUNCEMENT", item.id)
    db.commit(); db.refresh(item)
    return serialize_general_announcement(item)

@app.patch("/api/admin/general-announcements/{announcement_id}/unpublish")
def unpublish_general_announcement(announcement_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_department_publisher(user)
    item = db.get(models.GeneralAnnouncement, announcement_id)
    if not item: raise HTTPException(404, "General announcement not found")
    if not item.published: return serialize_general_announcement(item)
    item.published = False
    log_action(db, user, "GENERAL_ANNOUNCEMENT_WITHDRAWN", "GENERAL_ANNOUNCEMENT", item.id)
    db.commit(); db.refresh(item)
    return serialize_general_announcement(item)

@app.delete("/api/admin/general-announcements/{announcement_id}", status_code=204)
def delete_general_announcement(announcement_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_department_publisher(user)
    item = db.get(models.GeneralAnnouncement, announcement_id)
    if not item: raise HTTPException(404, "General announcement not found")
    if item.published: raise HTTPException(409, "Withdraw this announcement before deleting it")
    log_action(db, user, "GENERAL_ANNOUNCEMENT_DELETED", "GENERAL_ANNOUNCEMENT", item.id)
    db.delete(item); db.commit()

@app.get("/api/admin/contacts")
def admin_public_contacts(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_department_publisher(user)
    contacts = db.scalars(select(models.PublicContact).where(models.PublicContact.event_id.is_(None)).order_by(models.PublicContact.sort_order, models.PublicContact.name)).all()
    return [serialize_contact(contact) for contact in contacts]

@app.post("/api/admin/contacts")
def create_public_contact(payload: PublicContactIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_department_publisher(user)
    contact = models.PublicContact(event_id=None, created_by=user.id, **payload.model_dump())
    db.add(contact); db.flush(); log_action(db, user, "DEPARTMENT_CONTACT_CREATED", "PUBLIC_CONTACT", contact.id)
    db.commit(); db.refresh(contact)
    return serialize_contact(contact)

@app.patch("/api/admin/contacts/{contact_id}")
def update_public_contact(contact_id: int, payload: PublicContactIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_department_publisher(user)
    contact = db.get(models.PublicContact, contact_id)
    if not contact or contact.event_id is not None: raise HTTPException(404, "Department contact not found")
    for field, value in payload.model_dump().items(): setattr(contact, field, value)
    log_action(db, user, "DEPARTMENT_CONTACT_UPDATED", "PUBLIC_CONTACT", contact.id)
    db.commit(); db.refresh(contact)
    return serialize_contact(contact)

@app.delete("/api/admin/contacts/{contact_id}", status_code=204)
def delete_public_contact(contact_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_department_publisher(user)
    contact = db.get(models.PublicContact, contact_id)
    if not contact or contact.event_id is not None: raise HTTPException(404, "Department contact not found")
    log_action(db, user, "DEPARTMENT_CONTACT_DELETED", "PUBLIC_CONTACT", contact.id)
    db.delete(contact); db.commit()

@app.get("/api/admin/events/{event_id}/contacts")
def admin_event_contacts(event_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "view", db)
    contacts = db.scalars(select(models.PublicContact).where(models.PublicContact.event_id == event_id).order_by(models.PublicContact.sort_order, models.PublicContact.name)).all()
    return [serialize_contact(contact) for contact in contacts]

@app.post("/api/admin/events/{event_id}/contacts")
def create_event_contact(event_id: int, payload: PublicContactIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "manage_event_team", db)
    if not db.get(models.Event, event_id): raise HTTPException(404, "Event not found")
    contact = models.PublicContact(event_id=event_id, created_by=user.id, **payload.model_dump())
    db.add(contact); db.flush(); log_action(db, user, "EVENT_CONTACT_CREATED", "PUBLIC_CONTACT", contact.id, event_id)
    db.commit(); db.refresh(contact)
    return serialize_contact(contact)

@app.patch("/api/admin/event-contacts/{contact_id}")
def update_event_contact(contact_id: int, payload: PublicContactIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    contact = db.get(models.PublicContact, contact_id)
    if not contact or contact.event_id is None: raise HTTPException(404, "Event contact not found")
    require_event_permission(user, contact.event_id, "manage_event_team", db)
    for field, value in payload.model_dump().items(): setattr(contact, field, value)
    log_action(db, user, "EVENT_CONTACT_UPDATED", "PUBLIC_CONTACT", contact.id, contact.event_id)
    db.commit(); db.refresh(contact)
    return serialize_contact(contact)

@app.delete("/api/admin/event-contacts/{contact_id}", status_code=204)
def delete_event_contact(contact_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    contact = db.get(models.PublicContact, contact_id)
    if not contact or contact.event_id is None: raise HTTPException(404, "Event contact not found")
    require_event_permission(user, contact.event_id, "manage_event_team", db)
    log_action(db, user, "EVENT_CONTACT_DELETED", "PUBLIC_CONTACT", contact.id, contact.event_id)
    db.delete(contact); db.commit()

@app.get("/api/admin/audit")
def audit_logs(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    if is_root(user): rows = db.scalars(select(models.AuditLog).order_by(desc(models.AuditLog.created_at)).limit(250)).all()
    else:
        ids = [a.event_id for a in user.assignments]
        rows = db.scalars(select(models.AuditLog).where(models.AuditLog.event_id.in_(ids)).order_by(desc(models.AuditLog.created_at)).limit(250)).all() if ids else []
    return [{"id": r.id, "actor_id": r.actor_id, "event_id": r.event_id, "action": r.action, "entity_type": r.entity_type,
             "entity_id": r.entity_id, "detail": _json(r.detail, {}), "created_at": r.created_at.isoformat()} for r in rows]

@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database health check failed")
    return {"status": "ok", "database": "ok", "service": "sports-at-paradox-2027"}
