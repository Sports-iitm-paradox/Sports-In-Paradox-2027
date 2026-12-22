"""Administrative bootstrap commands for a fresh, non-demo deployment."""
import argparse
from getpass import getpass
from sqlalchemy import select
from .database import Base, engine, SessionLocal
from .models import User
from .security import hash_password


def create_core(name: str, email: str, password: str):
    """Create the initial Core account; never place the password in shell history."""
    normalized_email = email.lower().strip()
    normalized_name = name.strip()
    if not normalized_name or not normalized_email:
        raise SystemExit("Name and email are required")
    if len(password) < 12:
        raise SystemExit("Password must be at least 12 characters")

    Base.metadata.create_all(bind=engine)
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


def main():
    parser = argparse.ArgumentParser(description="Sports at Paradox admin utilities")
    sub = parser.add_subparsers(dest="command", required=True)
    core = sub.add_parser("create-core", help="Create the first Core account")
    core.add_argument("--name", required=True)
    core.add_argument("--email", required=True)
    core.add_argument("--password", help="Optional; prefer the secure interactive prompt")
    args = parser.parse_args()
    if args.command == "create-core":
        password = args.password
        if password is None:
            password = getpass("New Core password (minimum 12 characters): ")
            confirm = getpass("Confirm password: ")
            if password != confirm:
                raise SystemExit("Passwords do not match")
        create_core(args.name, args.email, password)


if __name__ == "__main__":
    main()
