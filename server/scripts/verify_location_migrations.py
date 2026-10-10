"""Exercise destructive downgrade only on the dedicated local validation database."""

import asyncio
import os
import subprocess
import sys
import uuid

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings


async def probe(insert: bool) -> None:
    engine = create_async_engine(get_settings().database_url)
    async with engine.begin() as connection:
        if insert:
            for code in ("validation.read", "LEGACY_VALIDATION"):
                await connection.execute(
                    text(
                        "INSERT INTO permissions (id, code, name) VALUES (:id, :code, :code)"
                    ),
                    {"id": uuid.uuid4(), "code": code},
                )
        else:
            rows = list(
                (
                    await connection.execute(
                        text(
                            "SELECT code, module, is_active, updated_at IS NOT NULL FROM permissions WHERE code IN ('validation.read', 'LEGACY_VALIDATION') ORDER BY code"
                        )
                    )
                ).all()
            )
            assert rows == [
                ("LEGACY_VALIDATION", "system", True, True),
                ("validation.read", "validation", True, True),
            ], rows
            await connection.execute(
                text(
                    "DELETE FROM permissions WHERE code IN ('validation.read', 'LEGACY_VALIDATION')"
                )
            )
            print("Legacy permission backfill verified (prefix and neutral fallback).")
    await engine.dispose()


def main() -> None:
    url = make_url(get_settings().database_url)
    if url.database != "vmis_locations_validation" or url.host not in {
        "localhost",
        "127.0.0.1",
    }:
        raise SystemExit(
            "Refusing downgrade outside the dedicated local validation database"
        )
    env = dict(os.environ)
    env["DATABASE_URL"] = url.render_as_string(hide_password=False)
    for target in ("20260927_0002", "head"):
        action = "downgrade" if target != "head" else "upgrade"
        subprocess.run(
            [sys.executable, "-m", "alembic", action, target], check=True, env=env
        )
        asyncio.run(probe(insert=action == "downgrade"))
    print("Locations downgrade/upgrade verified.")


if __name__ == "__main__":
    main()
