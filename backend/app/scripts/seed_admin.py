"""Secure CLI script to seed the initial TAG-VB Admin user from env vars or CLI flags."""

import argparse
import sys

from pydantic import EmailStr, TypeAdapter
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import get_session_factory
from app.models.enums import AccountStatus, UserRole
from app.models.user import User
from app.schemas.auth import validate_password_strength

_EMAIL_ADAPTER = TypeAdapter(EmailStr)


def seed_admin(email: str, password: str, full_name: str, phone: str | None = None) -> bool:
    """Create an initial Admin user if one does not already exist. Returns True if created."""
    normalized_email = str(_EMAIL_ADAPTER.validate_python(email.strip())).lower()

    validate_password_strength(password)
    cleaned_name = full_name.strip()
    if not cleaned_name:
        raise ValueError("Admin full name cannot be blank.")

    session_local = get_session_factory()
    with session_local() as db:
        existing = db.execute(select(User).where(User.email == normalized_email)).scalar_one_or_none()
        if existing is not None:
            if existing.role != UserRole.ADMIN:
                raise RuntimeError(
                    f"User '{normalized_email}' already exists with role '{existing.role.value}'."
                )
            print(f"Admin user '{normalized_email}' already exists (id={existing.id}). Skipping.")
            return False

        admin_user = User(
            email=normalized_email,
            password_hash=hash_password(password),
            full_name=cleaned_name,
            phone=phone.strip() if phone else None,
            role=UserRole.ADMIN,
            account_status=AccountStatus.ACTIVE,
        )
        db.add(admin_user)
        db.commit()
        db.refresh(admin_user)
        print(f"Created initial Admin user '{admin_user.email}' (id={admin_user.id}).")
        return True


def main() -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Seed initial TAG-VB Admin user.")
    parser.add_argument("--email", default=settings.ADMIN_EMAIL, help="Admin email address")
    parser.add_argument("--password", default=settings.ADMIN_PASSWORD, help="Admin password")
    parser.add_argument(
        "--full-name", default=settings.ADMIN_FULL_NAME, help="Admin display full name"
    )
    parser.add_argument("--phone", default=settings.ADMIN_PHONE, help="Optional admin phone")

    args = parser.parse_args()
    if not args.email or not args.password:
        print(
            "Error: ADMIN_EMAIL and ADMIN_PASSWORD must be provided via environment variables "
            "or --email / --password flags.",
            file=sys.stderr,
        )
        return 1

    try:
        seed_admin(
            email=args.email,
            password=args.password,
            full_name=args.full_name,
            phone=args.phone,
        )
        return 0
    except Exception as exc:
        print(f"Failed to seed admin: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
