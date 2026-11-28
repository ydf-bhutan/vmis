"""Validate both migration branches in newly created local disposable databases."""

import asyncio
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import asyncpg
from sqlalchemy.engine import make_url

from app.core.config import get_settings

SERVER = Path(__file__).resolve().parents[1]


def run_alembic(database_url, *arguments):
    environment = dict(os.environ, DATABASE_URL=database_url)
    subprocess.run(
        [sys.executable, "-m", "alembic", *arguments],
        cwd=SERVER,
        env=environment,
        check=True,
    )


async def main():
    url = make_url(get_settings().database_url)
    if url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("Validation requires a local PostgreSQL server")
    options = {
        "host": url.host,
        "port": url.port or 5432,
        "user": url.username,
        "password": url.password,
    }
    admin = await asyncpg.connect(**options, database="postgres")
    try:
        for starting_revision in (None, "20261008_0013", "20261012_0027"):
            database = f"vmis_framework_validation_{uuid4().hex}"
            await admin.execute(f'CREATE DATABASE "{database}"')
            connection = None
            try:
                database_url = url.set(database=database).render_as_string(
                    hide_password=False
                )
                if starting_revision:
                    run_alembic(database_url, "upgrade", starting_revision)
                connection = await asyncpg.connect(**options, database=database)
                legacy_id = uuid4()
                if starting_revision == "20261008_0013":
                    await connection.execute(
                        "INSERT INTO focus_areas (id, name) VALUES ($1, $2)",
                        legacy_id,
                        "Preserved legacy focus",
                    )
                    await connection.execute(
                        "INSERT INTO gnh_pillars (id, pillar_no, name) "
                        "VALUES ($1, 1, $2)",
                        legacy_id,
                        "Preserved legacy pillar",
                    )
                    await connection.execute(
                        "INSERT INTO audit_logs (id, action, module, status) "
                        "VALUES ($1, 'legacy.test', 'test', 'success')",
                        legacy_id,
                    )
                run_alembic(database_url, "upgrade", "head")
                assert (
                    await connection.fetchval("SELECT version_num FROM alembic_version")
                    == "20261012_0028"
                )
                assert (
                    await connection.fetchval("SELECT count(*) FROM alembic_version")
                    == 1
                )
                if starting_revision == "20261008_0013":
                    for table in ("gnh_pillars", "focus_areas"):
                        assert (
                            await connection.fetchval(
                                f"SELECT count(*) FROM {table} WHERE id = $1", legacy_id
                            )
                            == 1
                        )
                    assert (
                        await connection.fetchval(
                            "SELECT count(*) FROM legacy_audit_logs WHERE id = $1",
                            legacy_id,
                        )
                        == 1
                    )
                    assert await connection.fetchval("SELECT count(*) FROM sdgs") == 6
                    goal_number = await connection.fetchval(
                        "INSERT INTO sdgs (id, name) VALUES ($1, 'Identity validation') "
                        "RETURNING goal_number",
                        uuid4(),
                    )
                    assert goal_number == 7
                run_alembic(database_url, "check")
                print(f"PASS: {starting_revision or 'empty database'} -> unified head")
            finally:
                if connection is not None:
                    await connection.close()
                # Only drop the random database created by this iteration.
                assert database.startswith("vmis_framework_validation_")
                await admin.execute(f'DROP DATABASE "{database}"')
    finally:
        await admin.close()


if __name__ == "__main__":
    asyncio.run(main())
