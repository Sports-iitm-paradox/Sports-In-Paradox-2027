"""Safe administrative commands for initializing and bootstrapping a deployment."""
import argparse
from getpass import getpass

from sqlalchemy import select

from .database import Base, engine, SessionLocal
from . import models  # noqa: F401 - ensure all models are registered
from .models import User
from .schema import initialize_schema
from .security import hash_password


def create_core(name: str, email: str, password: str) -> None:
    """Create the initial Core account without exposing its password in shell history."""
    normalized_email = email.lower().strip()
    normalized_name = name.strip()
    if not normalized_name or not normalized_email:
        raise SystemExit("Name and email are required")
    if len(password) < 12:
        raise SystemExit("Password must be at least 12 characters")

    initialize_schema()
    db = SessionLocal()
    try:
        existing_core = db.scalar(select(User).where(User.department_role == "CORE").limit(1))
        if existing_core:
            raise SystemExit("A Core account already exists. Use Accounts & Roles to manage additional team accounts.")
        existing = db.scalar(select(User).where(User.email == normalized_email))
        if existing:
            raise SystemExit(f"An account already exists for {normalized_email}")
        user = User(name=normalized_name, email=normalized_email, password_hash=hash_password(password), department_role="CORE")
        db.add(user)
        db.commit()
        print(f"Created initial Core account: {user.email}")
    finally:
        db.close()


def clear_all_data() -> None:
    """Delete all application records while preserving the database schema."""
    initialize_schema()
    ordered_tables = list(reversed(Base.metadata.sorted_tables))
    with engine.begin() as connection:
        for table in ordered_tables:
            connection.execute(table.delete())
    print("All application records have been deleted. The schema and built-in house list remain available.")


def _read_password() -> str:
    password = getpass("New Core password (minimum 12 characters): ")
    confirm = getpass("Confirm password: ")
    if password != confirm:
        raise SystemExit("Passwords do not match")
    return password


def main() -> None:
    parser = argparse.ArgumentParser(description="Sports at Paradox database and administrator utilities")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Create/update the empty application schema; does not create events or users")
    core = sub.add_parser("create-core", help="Create the first Core account")
    core.add_argument("--name", required=True)
    core.add_argument("--email", required=True)
    core.add_argument("--password", help="Optional; prefer the secure interactive prompt")
    sub.add_parser("clear-data", help="Delete ALL users, events, fixtures, results, announcements and audit records")

    args = parser.parse_args()
    if args.command == "init-db":
        initialize_schema()
        print("Database schema is ready. No demo events, users, fixtures or announcements were created.")
    elif args.command == "create-core":
        create_core(args.name, args.email, args.password if args.password is not None else _read_password())
    elif args.command == "clear-data":
        print("WARNING: this permanently deletes every user, event, fixture, result, announcement, custom section and audit entry.")
        confirmation = input('Type "CLEAR ALL SPORTS DATA" to continue: ').strip()
        if confirmation != "CLEAR ALL SPORTS DATA":
            raise SystemExit("Confirmation did not match. No data was deleted.")
        clear_all_data()


if __name__ == "__main__":
    main()
