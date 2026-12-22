"""Fail the Vercel build if Python dependencies or the FastAPI entrypoint are missing.

Vercel runs this after installing Python dependencies. This moves missing-package
failures from runtime (HTTP 500) to deployment time with an explicit traceback.
"""
from importlib import import_module

REQUIRED_MODULES = (
    "fastapi",
    "uvicorn",
    "sqlalchemy",
    "pydantic",
    "multipart",
    "psycopg",
    "dotenv",
)

for module_name in REQUIRED_MODULES:
    import_module(module_name)
    print(f"[vercel-build-check] imported {module_name}")

from app.main import app  # noqa: E402

if not callable(getattr(app, "__call__", None)):
    raise SystemExit("[vercel-build-check] app.main:app is not an ASGI application")

print("[vercel-build-check] FastAPI entrypoint app.main:app is importable")
