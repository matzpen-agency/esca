#!/usr/bin/env python3
import asyncio
import sys
import os
from typing import Optional

# Add the necessary paths to sys.path
# Get the absolute path of the project root
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)

sys.path.append(os.path.join(PROJECT_ROOT, "packages/esca-core/src"))
sys.path.append(os.path.join(PROJECT_ROOT, "apps/esca-broker"))

# Handle potential DATABASE_URL override for local host execution
if "DATABASE_URL" in os.environ:
    db_url = os.environ["DATABASE_URL"]
else:
    # Default to localhost if not specified, since scripts are usually run from host
    db_url = "postgresql+asyncpg://postgres:postgres@localhost:5432/esca"
    os.environ["DATABASE_URL"] = db_url

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlmodel import select
from broker_app.config import settings
from broker_app.api.deps import get_pg_ssl_config
from esca_core.models import User

async def list_users():
    print(f"Connecting to {settings.DATABASE_URL}...")
    engine_kwargs = {"echo": False, "connect_args": {"ssl": get_pg_ssl_config()}}
    engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)

    try:
        async with AsyncSession(engine) as session:
            stmt = select(User)
            result = await session.execute(stmt)
            users = result.scalars().all()
            
            if not users:
                print("No users found in database.")
                return

            print(f"\n{'ID':<40} | {'Email':<30} | {'Admin':<6} | {'Provider':<10}")
            print("-" * 95)
            for user in users:
                print(f"{str(user.id):<40} | {user.email:<30} | {str(user.is_admin):<6} | {user.provider:<10}")
    except Exception as e:
        print(f"Error: Could not connect to database or query users: {e}")
        print("\nTip: If you are running this from outside Docker, ensure DATABASE_URL points to localhost.")
        print("Example: DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/esca python scripts/manage_admins.py list")

async def promote_user(email: str):
    engine_kwargs = {"echo": False, "connect_args": {"ssl": get_pg_ssl_config()}}
    engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)

    try:
        async with AsyncSession(engine) as session:
            stmt = select(User).where(User.email == email)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()

            if not user:
                print(f"Error: User with email '{email}' not found.")
                return

            if user.is_admin:
                print(f"User '{email}' is already an admin.")
                return

            user.is_admin = True
            session.add(user)
            await session.commit()
            print(f"Success: User '{email}' has been promoted to admin.")
    except Exception as e:
        print(f"Error: {e}")

async def demote_user(email: str):
    engine_kwargs = {"echo": False, "connect_args": {"ssl": get_pg_ssl_config()}}
    engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)

    try:
        async with AsyncSession(engine) as session:
            stmt = select(User).where(User.email == email)
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()

            if not user:
                print(f"Error: User with email '{email}' not found.")
                return

            if not user.is_admin:
                print(f"User '{email}' is not an admin.")
                return

            user.is_admin = False
            session.add(user)
            await session.commit()
            print(f"Success: User '{email}' is no longer an admin.")
    except Exception as e:
        print(f"Error: {e}")

def print_usage():
    print("Esca Admin Management Tool")
    print("--------------------------")
    print("Usage:")
    print("  python scripts/manage_admins.py list")
    print("  python scripts/manage_admins.py add <email>")
    print("  python scripts/manage_admins.py remove <email>")
    print("\nEnvironment Variables:")
    print("  DATABASE_URL: Override the database connection string.")

async def main():
    if len(sys.argv) < 2:
        print_usage()
        return

    cmd = sys.argv[1]

    if cmd == "list":
        await list_users()
    elif cmd == "add":
        if len(sys.argv) < 3:
            print("Error: Please provide an email address.")
            return
        await promote_user(sys.argv[2])
    elif cmd == "remove":
        if len(sys.argv) < 3:
            print("Error: Please provide an email address.")
            return
        await demote_user(sys.argv[2])
    else:
        print(f"Unknown command: {cmd}")
        print_usage()

if __name__ == "__main__":
    asyncio.run(main())
