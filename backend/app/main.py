from __future__ import annotations
import json, re
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy import select, desc, inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from .config import settings
from .database import Base, engine, get_db, SessionLocal
from . import models
from .security import hash_password, verify_password, create_access_token, decode_access_token

Base.metadata.create_all(bind=engine)
# Lightweight forward-compatible schema update for existing SQLite/PostgreSQL installs.
# create_all creates new tables but does not add new columns to existing tables.
event_columns = {column["name"] for column in inspect(engine).get_columns("events")}
match_columns = {column["name"] for column in inspect(engine).get_columns("matches")}
with engine.begin() as connection:
    if "competition_mode" not in event_columns:
        connection.execute(text("ALTER TABLE events ADD COLUMN competition_mode VARCHAR(20) NOT NULL DEFAULT 'OPEN'"))
    if "participant_a_house" not in match_columns:
        connection.execute(text("ALTER TABLE matches ADD COLUMN participant_a_house VARCHAR(120) NOT NULL DEFAULT ''"))
    if "participant_b_house" not in match_columns:
        connection.execute(text("ALTER TABLE matches ADD COLUMN participant_b_house VARCHAR(120) NOT NULL DEFAULT ''"))
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Independent tournament information and event administration platform.",
    docs_url=None if settings.app_env == "production" else "/docs",
    redoc_url=None if settings.app_env == "production" else "/redoc",
    openapi_url=None if settings.app_env == "production" else "/openapi.json",
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False, allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"], allow_headers=["Authorization", "Content-Type"], max_age=600)


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if settings.app_env == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    if request.url.path.startswith("/api/admin") or request.url.path.startswith("/api/auth"):
        response.headers["Cache-Control"] = "no-store, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response

bearer = HTTPBearer(auto_error=False)
DEPARTMENT_ROLES = {"CORE", "DEPUTY_CORE", "SUPER_COORDINATOR", "COORDINATOR", "VOLUNTEER"}
EVENT_ROLES = {"EVENT_HEAD", "EVENT_DEPUTY_HEAD", "EVENT_VOLUNTEER"}
ALLOWED_EVENT_PERMISSIONS = {"view", "edit_content", "manage_fixtures", "submit_results", "approve_results", "publish", "manage_announcements", "manage_sections", "manage_event_team"}
CATEGORIES = {"PHYSICAL_SPORT", "ATHLETICS", "CHESS"}
COMPETITION_MODES = {"INTER_HOUSE", "OPEN"}
HOUSE_NAMES = [
    "Sundarbans", "Saranda", "Nilgiri", "Nallamala", "Pichavram", "Bandipur",
    "Wayanad", "Namdapha", "Gir", "Kaziranga", "Corbett", "Kanha",
]
HOUSE_LOOKUP = {name.casefold(): name for name in HOUSE_NAMES}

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
    accent: str = "#d8f36a"
    published: bool = True
    status: str = "PUBLISHED"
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
    title: str
    body: str
    priority: str = "NORMAL"
    published: bool = False

class SectionIn(BaseModel):
    title: str
    section_type: str = "RICH_TEXT"
    content: str = ""
    sort_order: int = 0
    visible: bool = True

class SectionPatch(BaseModel):
    title: str | None = None
    section_type: str | None = None
    content: str | None = None
    sort_order: int | None = None
    visible: bool | None = None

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
                           for s in sorted(event.sections, key=lambda x: x.sort_order) if include_private or s.visible]}
    return result

def serialize_match(m: models.Match, public: bool = False):
    result_visible = not public or m.result_state == "PUBLISHED"
    public_status = m.status if result_visible or m.status not in {"RESULT_SUBMITTED"} else "UPCOMING"
    return {"id": m.id, "event_id": m.event_id, "title": m.title, "round_name": m.round_name, "category_name": m.category_name,
            "participant_a": m.participant_a, "participant_b": m.participant_b, "participant_a_house": m.participant_a_house or (canonical_house_name(m.participant_a) if m.event and (m.event.competition_mode or "OPEN") == "INTER_HOUSE" else "") or "", "participant_b_house": m.participant_b_house or (canonical_house_name(m.participant_b) if m.event and (m.event.competition_mode or "OPEN") == "INTER_HOUSE" else "") or "", "venue": m.venue,
            "scheduled_at": m.scheduled_at.isoformat() if m.scheduled_at else None, "status": public_status,
            "score": _json(m.score, {}) if result_visible else {}, "result_summary": m.result_summary if result_visible else "",
            "winner": m.winner if result_visible else "", "result_state": m.result_state if result_visible else "NONE",
            "updated_at": m.updated_at.isoformat() if m.updated_at else None}

def serialize_performance(p: models.PerformanceResult, public: bool = False):
    return {"id": p.id, "event_id": p.event_id, "category_name": p.category_name, "participant_name": p.participant_name,
            "house_name": p.house_name, "performance_label": p.performance_label, "performance_value": p.performance_value,
            "performance_unit": p.performance_unit, "direction": p.direction, "note": p.note,
            "result_state": p.result_state if not public or p.result_state == "PUBLISHED" else "NONE",
            "updated_at": p.updated_at.isoformat() if p.updated_at else None}

def serialize_announcement(a: models.Announcement):
    return {"id": a.id, "event_id": a.event_id, "title": a.title, "body": a.body, "priority": a.priority,
            "published": a.published, "created_at": a.created_at.isoformat() if a.created_at else None}

def log_action(db: Session, actor: models.User | None, action: str, entity_type: str, entity_id: int | None, event_id: int | None = None, detail: dict | None = None):
    db.add(models.AuditLog(actor_id=actor.id if actor else None, event_id=event_id, action=action, entity_type=entity_type,
                           entity_id=entity_id, detail=json.dumps(detail or {})))

def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> models.User:
    if not creds:
        raise HTTPException(status_code=401, detail="Sign in to access the management portal")
    user_id = decode_access_token(creds.credentials)
    user = db.get(models.User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="This account is unavailable")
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

def slugify(value: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", value.lower())).strip("-")

# ----- Authentication -----
@app.post("/api/auth/login")
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(models.User).where(models.User.email == payload.email.lower().strip()))
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    return {"access_token": create_access_token(user.id), "token_type": "bearer", "user": serialize_user(user)}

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
    log_action(db, user, "PASSWORD_CHANGED", "USER", user.id)
    db.commit()
    return {"ok": True, "message": "Password updated"}

# ----- Public portal: no authentication -----
@app.get("/api/public/houses")
def public_houses():
    return [{"name": name, "slug": name.casefold()} for name in HOUSE_NAMES]

@app.get("/api/public/events")
def public_events(db: Session = Depends(get_db)):
    events = db.scalars(select(models.Event).where(models.Event.published.is_(True)).order_by(models.Event.category, models.Event.name)).all()
    return [serialize_event(e) for e in events]

@app.get("/api/public/events/{slug}")
def public_event(slug: str, db: Session = Depends(get_db)):
    event = db.scalar(select(models.Event).options(selectinload(models.Event.sections)).where(models.Event.slug == slug, models.Event.published.is_(True)))
    if not event: raise HTTPException(status_code=404, detail="Event not found")
    data = serialize_event(event)
    data["matches"] = [serialize_match(m, public=True) for m in db.scalars(select(models.Match).where(models.Match.event_id == event.id, models.Match.status != "DRAFT").order_by(models.Match.scheduled_at)).all()]
    data["announcements"] = [serialize_announcement(a) for a in db.scalars(select(models.Announcement).where(models.Announcement.event_id == event.id, models.Announcement.published.is_(True)).order_by(desc(models.Announcement.created_at))).all()]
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

@app.get("/api/public/fixtures")
def public_fixtures(db: Session = Depends(get_db)):
    """Public fixture feed for the match centre. Result details are redacted until published."""
    rows = db.scalars(
        select(models.Match)
        .join(models.Event)
        .options(selectinload(models.Match.event))
        .where(models.Event.published.is_(True), models.Match.status != "DRAFT")
        .order_by(models.Match.scheduled_at.asc().nulls_last(), models.Match.id.desc())
        .limit(100)
    ).all()
    return [
        {
            **serialize_match(match, public=True),
            "event_name": match.event.name,
            "event_slug": match.event.slug,
            "sport_type": match.event.sport_type,
            "category": match.event.category,
            "competition_mode": match.event.competition_mode or "OPEN",
        }
        for match in rows
    ]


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
def public_announcements(db: Session = Depends(get_db)):
    rows = db.scalars(select(models.Announcement).join(models.Event).where(models.Announcement.published.is_(True), models.Event.published.is_(True)).order_by(desc(models.Announcement.created_at)).limit(30)).all()
    return [{**serialize_announcement(a), "event_name": a.event.name, "event_slug": a.event.slug} for a in rows]

# ----- Admin overview and user management -----
@app.get("/api/admin/overview")
def admin_overview(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    events = db.scalars(select(models.Event).order_by(models.Event.name)).all()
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
                         status=payload.status, page_config=json.dumps(payload.page_config), scoring_config=json.dumps(payload.scoring_config))
    db.add(event); db.flush(); log_action(db, user, "EVENT_CREATED", "EVENT", event.id, event.id); db.commit(); db.refresh(event)
    return serialize_event(event, include_private=True)

@app.patch("/api/admin/events/{event_id}")
def patch_event(event_id: int, payload: EventPatch, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "edit_content", db)
    event = db.get(models.Event, event_id)
    if not event: raise HTTPException(404, "Event not found")
    changes = payload.model_dump(exclude_unset=True)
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
    changes = payload.model_dump(exclude_unset=True)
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

# ----- Fixture and result management -----
@app.get("/api/admin/events/{event_id}/matches")
def admin_matches(event_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "view", db)
    return [serialize_match(m) for m in db.scalars(select(models.Match).where(models.Match.event_id == event_id).order_by(models.Match.scheduled_at)).all()]

@app.post("/api/admin/events/{event_id}/matches")
def create_match(event_id: int, payload: MatchIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "manage_fixtures", db)
    event = db.get(models.Event, event_id)
    if not event:
        raise HTTPException(404, "Event not found")
    data = payload.model_dump()
    if (event.competition_mode or "OPEN") == "INTER_HOUSE":
        house_a = canonical_house_name(data.get("participant_a_house")) or canonical_house_name(data["participant_a"])
        house_b = canonical_house_name(data.get("participant_b_house")) or canonical_house_name(data["participant_b"])
        if not house_a or not house_b:
            raise HTTPException(422, detail={"message": "Select an official house affiliation for both participants in an inter-house fixture.", "houses": HOUSE_NAMES})
        if house_a == house_b:
            raise HTTPException(422, "An inter-house fixture must be between two different houses")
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
def submit_result(match_id: int, payload: ResultIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    match = db.get(models.Match, match_id)
    if not match: raise HTTPException(404, "Match not found")
    require_event_permission(user, match.event_id, "submit_results", db)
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
    match.score = json.dumps(payload.score); match.result_summary = payload.result_summary; match.winner = winner
    match.result_state = "SUBMITTED"; match.submitted_by = user.id; match.approved_by = None
    match.status = "RESULT_SUBMITTED"
    log_action(db, user, "RESULT_SUBMITTED", "MATCH", match.id, match.event_id, {"winner": payload.winner}); db.commit(); db.refresh(match)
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
    match.result_state = "PUBLISHED"; match.status = "COMPLETED"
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
def admin_announcements(event_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "view", db)
    return [serialize_announcement(a) for a in db.scalars(select(models.Announcement).where(models.Announcement.event_id == event_id).order_by(desc(models.Announcement.created_at))).all()]

@app.post("/api/admin/events/{event_id}/announcements")
def create_announcement(event_id: int, payload: AnnouncementIn, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    require_event_permission(user, event_id, "manage_announcements", db)
    announcement = models.Announcement(event_id=event_id, created_by=user.id, **payload.model_dump())
    db.add(announcement); db.flush(); log_action(db, user, "ANNOUNCEMENT_CREATED", "ANNOUNCEMENT", announcement.id, event_id); db.commit(); db.refresh(announcement)
    return serialize_announcement(announcement)

@app.patch("/api/admin/announcements/{announcement_id}/publish")
def publish_announcement(announcement_id: int, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    announcement = db.get(models.Announcement, announcement_id)
    if not announcement: raise HTTPException(404, "Announcement not found")
    require_event_permission(user, announcement.event_id, "publish", db)
    announcement.published = True
    log_action(db, user, "ANNOUNCEMENT_PUBLISHED", "ANNOUNCEMENT", announcement.id, announcement.event_id); db.commit()
    return serialize_announcement(announcement)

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

# ----- Demo seed -----
def seed_demo_data():
    db = SessionLocal()
    try:
        if db.scalar(select(models.User).limit(1)): return
        core = models.User(name="Sports Core", email="core@sports.paradox", password_hash=hash_password("ParadoxCore2027!"), department_role="CORE")
        deputy = models.User(name="Deputy Core", email="deputy@sports.paradox", password_hash=hash_password("ParadoxDeputy2027!"), department_role="DEPUTY_CORE")
        sc = models.User(name="Super Coordinator", email="super@sports.paradox", password_hash=hash_password("ParadoxSuper2027!"), department_role="SUPER_COORDINATOR")
        coordinator = models.User(name="Event Coordinator", email="coordinator@sports.paradox", password_hash=hash_password("ParadoxCoord2027!"), department_role="COORDINATOR")
        volunteer = models.User(name="Department Volunteer", email="volunteer@sports.paradox", password_hash=hash_password("ParadoxVolunteer2027!"), department_role="VOLUNTEER")
        event_head = models.User(name="Cricket Event Head", email="cricket.head@sports.paradox", password_hash=hash_password("CricketHead2027!"))
        event_deputy = models.User(name="Cricket Event Deputy", email="cricket.deputy@sports.paradox", password_hash=hash_password("CricketDeputy2027!"))
        event_volunteer = models.User(name="Cricket Event Volunteer", email="cricket.volunteer@sports.paradox", password_hash=hash_password("CricketVolunteer2027!"))
        db.add_all([core, deputy, sc, coordinator, volunteer, event_head, event_deputy, event_volunteer]); db.flush()
        event_defs = [
            ("cricket", "Cricket", "PHYSICAL_SPORT", "Cricket", "House cricket championship", "A house-wise cricket competition with league fixtures and knockout rounds."),
            ("football", "Football", "PHYSICAL_SPORT", "Football", "The beautiful game", "House-wise football fixtures, results and tournament updates."),
            ("badminton", "Badminton", "PHYSICAL_SPORT", "Badminton", "Every rally counts", "Singles and doubles categories with draws and round-wise results."),
            ("volleyball", "Volleyball", "PHYSICAL_SPORT", "Volleyball", "Play as one", "House-wise volleyball competition and set-wise results."),
            ("basketball", "Basketball", "PHYSICAL_SPORT", "Basketball", "Own the court", "Fixtures, quarter scores and results."),
            ("chess", "Chess", "CHESS", "Chess", "Think ahead", "Pairings, round-wise results and tournament standings."),
            ("kampus-run", "Kampus Run", "ATHLETICS", "Road Running", "Run your race", "Race information, reporting instructions and official timings."),
            ("athletics", "Athletics", "ATHLETICS", "Athletics", "Track and field", "Performance results and rankings across athletics events."),
        ]
        events = []
        for slug, name, category, sport, tagline, description in event_defs:
            cfg = {"modules": ["OVERVIEW", "SCHEDULE", "RESULTS", "ANNOUNCEMENTS", "RULES"], "layout": "standard"}
            if slug in {"cricket", "football", "volleyball"}: cfg["modules"].insert(3, "POINTS_TABLE")
            if slug == "badminton": cfg["modules"] = ["OVERVIEW", "CATEGORIES", "DRAWS", "SCHEDULE", "RESULTS", "ANNOUNCEMENTS", "RULES"]
            if slug == "chess": cfg["modules"] = ["OVERVIEW", "PAIRINGS", "STANDINGS", "RESULTS", "ANNOUNCEMENTS", "RULES"]
            if slug in {"kampus-run", "athletics"}: cfg["modules"] = ["OVERVIEW", "CATEGORIES", "ROUTE", "SCHEDULE", "LEADERBOARD", "RESULTS", "ANNOUNCEMENTS", "RULES"]
            scoring = {"points_per_win": 1, "points_per_draw": 0.5} if category == "CHESS" else {"points_per_win": 3, "points_per_draw": 1}
            ev = models.Event(slug=slug, name=name, category=category, sport_type=sport, tagline=tagline, description=description, competition_mode="INTER_HOUSE" if slug in {"cricket", "football", "volleyball"} else "OPEN",
                              accent="#d8f36a", published=True, status="PUBLISHED", page_config=json.dumps(cfg), scoring_config=json.dumps(scoring))
            events.append(ev)
        db.add_all(events); db.flush()
        cricket = next(e for e in events if e.slug == "cricket")
        # Department assignments and the cricket event team demonstrate separate scopes.
        assignment_rows = [
            models.EventAssignment(user_id=sc.id, event_id=cricket.id, event_role="SUPER_COORDINATOR", permissions=json.dumps(DEFAULT_PERMISSIONS["SUPER_COORDINATOR"])),
            models.EventAssignment(user_id=coordinator.id, event_id=cricket.id, event_role="COORDINATOR", permissions=json.dumps(DEFAULT_PERMISSIONS["COORDINATOR"])),
            models.EventAssignment(user_id=volunteer.id, event_id=cricket.id, event_role="VOLUNTEER", permissions=json.dumps(DEFAULT_PERMISSIONS["VOLUNTEER"])),
            models.EventAssignment(user_id=event_head.id, event_id=cricket.id, event_role="EVENT_HEAD", permissions=json.dumps(DEFAULT_PERMISSIONS["EVENT_HEAD"])),
            models.EventAssignment(user_id=event_deputy.id, event_id=cricket.id, event_role="EVENT_DEPUTY_HEAD", permissions=json.dumps(DEFAULT_PERMISSIONS["EVENT_DEPUTY_HEAD"])),
            models.EventAssignment(user_id=event_volunteer.id, event_id=cricket.id, event_role="EVENT_VOLUNTEER", permissions=json.dumps(DEFAULT_PERMISSIONS["EVENT_VOLUNTEER"])),
        ]
        db.add_all(assignment_rows)
        db.add(models.Match(event_id=cricket.id, title="Opening Match", round_name="League Stage", participant_a="Sundarbans", participant_b="Saranda", participant_a_house="Sundarbans", participant_b_house="Saranda", venue="Main Cricket Ground", status="UPCOMING"))
        db.add(models.Match(event_id=cricket.id, title="Second Match", round_name="League Stage", participant_a="Nilgiri", participant_b="Nallamala", participant_a_house="Nilgiri", participant_b_house="Nallamala", venue="Main Cricket Ground", status="UPCOMING"))
        db.add(models.CustomSection(event_id=cricket.id, title="Tournament format", section_type="RICH_TEXT", content="The tournament format and playing conditions will be published by the event team.", sort_order=10, visible=True))
        db.add(models.Announcement(event_id=cricket.id, title="Welcome to Cricket at Paradox", body="The official fixtures and event information will be published here.", priority="NORMAL", published=True, created_by=core.id))
        db.commit()
    finally:
        db.close()

if settings.seed_demo:
    seed_demo_data()
