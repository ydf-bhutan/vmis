"""Guarded migration round trip against an empty disposable onboarding schema."""

import asyncio
import subprocess
import sys

from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.db.base import Base
from app.db.models import register_models


async def verify_empty() -> None:
    url = make_url(get_settings().database_url)
    if url.host not in {"localhost", "127.0.0.1"} or not any(
        word in (url.database or "") for word in ("test", "validation")
    ):
        raise SystemExit("Use a local disposable validation/test database only")
    register_models()
    engine = create_async_engine(url)
    try:
        async with engine.connect() as connection:
            for table in Base.metadata.tables.values():
                onboarding_table = any(
                    part in str(table)
                    for part in [
                        "organization",
                        "coordinator",
                        "volunteer_consent",
                        "volunteer_profiles",
                        "audit_logs",
                        "workflow_events",
                        "email_verifications",
                    ]
                )
                if (
                    onboarding_table
                    and await connection.scalar(select(table.c.id).limit(1)) is not None
                ):
                    raise SystemExit(
                        f"Round trip refused: {table.name} contains records"
                    )
            if await connection.scalar(
                text(
                    "SELECT user_id FROM user_profiles WHERE location_id IS NOT NULL LIMIT 1"
                )
            ):
                raise SystemExit(
                    "Round trip refused: personal location references exist"
                )
            if (
                await connection.scalar(text("SELECT version_num FROM alembic_version"))
                != "20261006_0005"
            ):
                raise SystemExit("Round trip requires onboarding head revision")
    finally:
        await engine.dispose()


def main():
    asyncio.run(verify_empty())
    for args in [["downgrade", "20261005_0004"], ["upgrade", "head"], ["check"]]:
        subprocess.run([sys.executable, "-m", "alembic", *args], check=True)
    print("Empty disposable onboarding downgrade/upgrade/schema check passed")


if __name__ == "__main__":
    main()
