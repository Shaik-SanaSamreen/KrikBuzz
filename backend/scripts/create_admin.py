"""CLI utility to provision or promote an admin user without hardcoding credentials.

Usage:
    python -m scripts.create_admin --email admin@example.com --name "Admin" --password "..."
Or via environment variables:
    ADMIN_EMAIL, ADMIN_NAME, ADMIN_PASSWORD
"""

import argparse
import asyncio
import os
import sys

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, dispose_engine
from app.core.security import hash_password
from app.models.user import User


async def provision_admin(email: str, name: str, password: str) -> None:
    normalized_email = email.strip().lower()
    if len(password) < 8:
        raise ValueError("Admin password must be at least 8 characters long.")

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.email == normalized_email))
        user = result.scalar_one_or_none()
        if user is None:
            user = User(
                name=name.strip(),
                email=normalized_email,
                password_hash=hash_password(password),
                role="admin",
            )
            db.add(user)
            action = "Created"
        else:
            user.name = name.strip()
            user.password_hash = hash_password(password)
            user.role = "admin"
            action = "Updated"

        await db.commit()
        print(f"{action} admin user: {user.email} (id={user.id})")

    await dispose_engine()


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision a Krikbuzz Live admin account.")
    parser.add_argument("--email", default=os.getenv("ADMIN_EMAIL"), help="Admin email address")
    parser.add_argument("--name", default=os.getenv("ADMIN_NAME", "Krikbuzz Admin"), help="Display name")
    parser.add_argument("--password", default=os.getenv("ADMIN_PASSWORD"), help="Admin password (>= 8 chars)")
    args = parser.parse_args()

    if not args.email or not args.password:
        print("Error: --email and --password (or ADMIN_EMAIL and ADMIN_PASSWORD) are required.", file=sys.stderr)
        return 1

    asyncio.run(provision_admin(args.email, args.name, args.password))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
