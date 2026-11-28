"""Verify only the new migration, refusing populated or non-test databases."""

import asyncio
import subprocess
import sys

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings


async def require_empty_catalogs() -> None:
    url = make_url(get_settings().database_url)
    if url.host not in {"localhost", "127.0.0.1"} or not any(
        word in (url.database or "") for word in ("validation", "test")
    ):
        raise SystemExit("Use a local disposable test/validation database only")
    engine = create_async_engine(url)
    try:
        async with engine.connect() as db:
            current = set(
                (
                    await db.scalars(text("SELECT version_num FROM alembic_version"))
                ).all()
            )
            if current != {"20261008_0018"}:
                raise SystemExit("Refusing to downgrade unrelated later migrations")
            for table in ("event_types", "skills"):
                count = await db.scalar(text(f"SELECT count(*) FROM {table}"))
                if count:
                    raise SystemExit("Refusing to downgrade populated catalogs")
    finally:
        await engine.dispose()


def main() -> None:
    # Validate the target before issuing any migration command.
    url = make_url(get_settings().database_url)
    if url.host not in {"localhost", "127.0.0.1"} or not any(
        word in (url.database or "") for word in ("validation", "test")
    ):
        raise SystemExit("Use a local disposable test/validation database only")
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "20261008_0018"], check=True
    )
    asyncio.run(require_empty_catalogs())
    subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "20261008_0017"], check=True
    )
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "20261008_0018"], check=True
    )
    print("Event/skill migration upgrade/downgrade/upgrade passed")


if __name__ == "__main__":
    main()
