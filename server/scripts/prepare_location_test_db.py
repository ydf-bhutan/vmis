"""Create a dedicated local validation database without touching application data."""

import asyncio

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings

TEST_DATABASE = "vmis_locations_validation"


async def main():
    url = make_url(get_settings().database_url)
    if url.host not in {"localhost", "127.0.0.1"}:
        raise SystemExit("This helper only provisions a local PostgreSQL test database")
    engine = create_async_engine(
        url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    async with engine.connect() as connection:
        exists = await connection.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": TEST_DATABASE},
        )
        if not exists:
            await connection.execute(
                text('CREATE DATABASE "vmis_locations_validation"')
            )
    await engine.dispose()
    # This local file contains connection credentials; it is gitignored.
    from pathlib import Path

    Path(".locations-test.env").write_text(
        "DATABASE_URL="
        + url.set(database=TEST_DATABASE).render_as_string(hide_password=False)
        + "\n",
        encoding="utf-8",
    )
    print("Dedicated local validation database ready:", TEST_DATABASE)


if __name__ == "__main__":
    asyncio.run(main())
