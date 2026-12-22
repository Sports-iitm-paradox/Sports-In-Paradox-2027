"""Environment-backed application settings with production safety checks."""
from __future__ import annotations

import os
from urllib.parse import urlsplit
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


def _parse_origins(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]


APP_ENV = os.getenv("APP_ENV", "production" if os.getenv("VERCEL") else "development").strip().lower()
_raw_seed_demo = os.getenv("SEED_DEMO")
_seed_demo_default = "false"


class Settings(BaseModel):
    app_name: str = "Sports at Paradox 2027 API"
    app_env: str = APP_ENV
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./sports_paradox.db").strip()
    jwt_secret: str = os.getenv("JWT_SECRET", "CHANGE-ME-IN-PRODUCTION-USE-A-LONG-RANDOM-SECRET")
    token_expiry_minutes: int = int(os.getenv("TOKEN_EXPIRY_MINUTES", "720"))
    cors_origins: list[str] = _parse_origins(
        os.getenv("CORS_ORIGINS", "" if APP_ENV == "production" else "http://localhost:5173,http://127.0.0.1:5173")
    )
    seed_demo: bool = (_raw_seed_demo or _seed_demo_default).strip().lower() == "true"  # Deprecated; demo seeding has been removed.


settings = Settings()


def validate_runtime_settings(config: Settings = settings) -> None:
    """Fail fast when production is configured with development-only defaults."""
    if config.token_expiry_minutes < 5 or config.token_expiry_minutes > 10080:
        raise RuntimeError("TOKEN_EXPIRY_MINUTES must be between 5 and 10080")

    if config.app_env != "production":
        return

    if len(config.jwt_secret) < 32 or config.jwt_secret.startswith("CHANGE-ME-"):
        raise RuntimeError("Production requires a unique JWT_SECRET of at least 32 characters")
    database_url = config.database_url.lower()
    if not database_url.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
        raise RuntimeError("Production requires a PostgreSQL DATABASE_URL using the Psycopg driver")
    if not config.cors_origins or "*" in config.cors_origins:
        raise RuntimeError("Production requires explicit CORS_ORIGINS; wildcard origins are not allowed")
    for origin in config.cors_origins:
        parsed = urlsplit(origin)
        if (parsed.scheme != "https" or not parsed.netloc or parsed.path not in ("", "/")
                or parsed.query or parsed.fragment or parsed.username or parsed.password):
            raise RuntimeError("Production CORS_ORIGINS must be exact HTTPS origins without paths, queries or credentials")
    if config.seed_demo:
        raise RuntimeError("SEED_DEMO must be false in production")


# Do not validate runtime-only secrets while this module is imported.
# Vercel imports the FastAPI entrypoint during build discovery, before
# deployment environment variables are necessarily injected. Validation is
# performed by the FastAPI application middleware before serving requests.
