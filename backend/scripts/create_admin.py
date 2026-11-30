"""
Secure initial Super Admin creation CLI for Taqwa Education Hub.
Never uses hardcoded or publicly known default passwords.

Usage:
  Interactive:
    python scripts/create_admin.py
  Non-interactive (CI/Provisioning via environment variables):
    ADMIN_EMAIL=... ADMIN_NAME=... ADMIN_PASSWORD=... python scripts/create_admin.py
"""
import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select

from app.core.bootstrap import bootstrap_rbac_and_institute
from app.core.database import SessionLocal
from app.core.security import hash_password, validate_password_strength
from app.models.auth import Role, User


def main() -> None:
    db = SessionLocal()
    try:
        bootstrap_rbac_and_institute(db)

        email = os.environ.get("ADMIN_EMAIL") or input("Super Admin Email: ").strip()
        full_name = os.environ.get("ADMIN_NAME") or input("Super Admin Full Name: ").strip()
        phone = os.environ.get("ADMIN_PHONE") or "9004698510"
        password = os.environ.get("ADMIN_PASSWORD")
        if not password:
            password = getpass.getpass("Super Admin Password (min 8 chars, upper/lower/digit/special): ")
            confirm = getpass.getpass("Confirm Password: ")
            if password != confirm:
                print("ERROR: Passwords do not match.")
                sys.exit(1)

        try:
            validate_password_strength(password)
        except ValueError as exc:
            print(f"ERROR: {exc}")
            sys.exit(1)

        email_norm = email.strip().lower()
        existing = db.execute(select(User).where(User.email == email_norm)).scalar_one_or_none()
        if existing:
            print(f"Account '{email_norm}' already exists (ID={existing.id}). Aborting to prevent overwrite.")
            sys.exit(0)

        super_role = db.execute(select(Role).where(Role.name == "super_admin")).scalar_one()
        admin_user = User(
            email=email_norm,
            full_name=full_name.strip(),
            phone=phone.strip(),
            role_id=super_role.id,
            password_hash=hash_password(password),
            is_active=True,
            must_change_password=False,
        )
        db.add(admin_user)
        db.commit()
        print(f"SUCCESS: Super Admin created -> {admin_user.email} (ID={admin_user.id})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
