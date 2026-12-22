"""Seed an initial organization and admin user from environment variables.

Usage:
    SEED_ADMIN_EMAIL=admin@example.com SEED_ADMIN_PASSWORD=StrongPassword123 \
    SEED_ADMIN_NAME="Admin User" SEED_ORG_NAME="Acme Corp" python -m scripts.seed_admin
"""

from __future__ import annotations

import os
import sys
import uuid

from sqlalchemy import func, select

from app.auth.security import hash_password
from app.database.api_store import get_session_factory
from app.database.models.orm_models import Organization, User
from app.database.repositories.sql_crm_repository import seed_demo_crm_for_org


def main() -> int:
    email = os.getenv("SEED_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("SEED_ADMIN_PASSWORD", "").strip()
    full_name = os.getenv("SEED_ADMIN_NAME", "Platform Admin").strip()
    org_name = os.getenv("SEED_ORG_NAME", "Default Organization").strip()

    if not email or not password:
        print(
            "Error: SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD environment variables are required.",
            file=sys.stderr,
        )
        return 1
    if len(password) < 8:
        print("Error: SEED_ADMIN_PASSWORD must be at least 8 characters.", file=sys.stderr)
        return 1

    factory = get_session_factory()
    with factory.begin() as session:
        existing_user = session.scalar(select(User).where(func.lower(User.email) == email))
        if existing_user:
            print(f"Admin user {email} already exists (org={existing_user.organization_id}).")
            return 0

        org = session.scalar(
            select(Organization).where(func.lower(Organization.name) == org_name.lower())
        )
        if not org:
            org = Organization(id=f"org_{uuid.uuid4().hex[:12]}", name=org_name)
            session.add(org)
            session.flush()

        user = User(
            id=f"usr_{uuid.uuid4().hex[:12]}",
            organization_id=org.id,
            email=email,
            name=full_name,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )
        session.add(user)
        print(f"Seeded admin user {email} in organization '{org.name}' ({org.id}).")
    seed_demo_crm_for_org(org.id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
