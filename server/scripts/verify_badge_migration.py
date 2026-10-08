"""Round-trip badge schema only on an empty local disposable test database."""

import asyncio
import subprocess
import sys

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings


async def empty_badges():
    engine = create_async_engine(get_settings().database_url)
    try:
        async with engine.connect() as db:
            if set(
                (
                    await db.scalars(text("SELECT version_num FROM alembic_version"))
                ).all()
            ) != {"20261008_0020"}:
                raise SystemExit("Refusing to downgrade unrelated later migrations")
            for table in ("recognition_rules", "recognition_levels"):
                if await db.scalar(text(f"SELECT count(*) FROM {table}")):
                    raise SystemExit("Refusing to downgrade populated badge tables")
    finally:
        await engine.dispose()


def main():
    url = make_url(get_settings().database_url)
    if url.host not in {"localhost", "127.0.0.1"} or not any(
        word in (url.database or "") for word in ("test", "validation")
    ):
        raise SystemExit("Use a local disposable test/validation database only")
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "20261008_0020"], check=True
    )
    asyncio.run(empty_badges())
    for action, target in (
        ("downgrade", "20261008_0019"),
        ("upgrade", "20261008_0020"),
    ):
        subprocess.run([sys.executable, "-m", "alembic", action, target], check=True)
    print("Badge migration upgrade/downgrade/upgrade passed")


if __name__ == "__main__":
    main()
