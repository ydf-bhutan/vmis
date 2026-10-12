"""Validate both original branch upgrade paths in newly created LOCAL databases.

Usage: uv run python scripts/validate_merge_migrations.py --source-env PATH
No configured application database is migrated; no remote Git operation occurs.
"""

import argparse
import asyncio
import io
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

SERVER = Path(__file__).resolve().parents[1]


def migrate(cwd, url, target="head", command="upgrade"):
    env = dict(
        os.environ,
        DATABASE_URL=url,
        JWT_SECRET_KEY="merge-validation-only-secret-at-least-32-characters",
        APP_ENV="test",
        EMAIL_ENABLED="false",
        STORAGE_ENABLED="false",
    )
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [sys.executable, "-m", "alembic", command, target],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        # Alembic logs omit credentials; redact URL defensively before displaying.
        raise RuntimeError(
            (result.stdout + result.stderr).replace(url, "<validation database>")
        )


async def main(source_env):
    source = make_url(dotenv_values(source_env)["DATABASE_URL"])
    if source.host not in {"localhost", "127.0.0.1"}:
        raise RuntimeError("Validation provisioning is restricted to local PostgreSQL")
    stamp = os.environ.get("VMIS_MERGE_VALIDATION_RUN", uuid4().hex[:12])
    if not stamp.isalnum():
        raise ValueError("Run label must be alphanumeric")
    admin = create_async_engine(
        source.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    for label, branch in [
        ("fresh", None),
        ("development", "bd67c08c9a46a7d889e9e1c56215c79010dca4da"),
        ("feature", "ebe82bd58358c18006ce7fffccff15d25c029097"),
    ]:
        name = f"vmis_merge_validation_{stamp}_{label}"
        async with admin.connect() as connection:
            if await connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname=:name"), {"name": name}
            ):
                raise RuntimeError(
                    f"Database {name} already exists; choose another run label. Nothing was dropped."
                )
            await connection.execute(text(f'CREATE DATABASE "{name}"'))
        url = source.set(database=name).render_as_string(hide_password=False)
        if branch:
            archive = await asyncio.to_thread(
                subprocess.check_output,
                ["git", "archive", "--format=zip", branch, "server"],
                cwd=SERVER.parent,
            )
            with tempfile.TemporaryDirectory(
                prefix="vmis-branch-validation-"
            ) as directory:
                with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
                    zipped.extractall(directory)
                migrate(Path(directory) / "server", url)
            engine = create_async_engine(url)
            async with engine.begin() as connection:
                await connection.execute(
                    text("""INSERT INTO users (id,email,username,password_hash,status)
                    VALUES ('243b5c2d-8ea9-4610-b161-43bc7f4c3a45','migration-preserve@example.com','migration-preserve','test-only','ACTIVE')""")
                )
                await connection.execute(
                    text("""INSERT INTO user_profiles (user_id,first_name,last_name,phone)
                    VALUES ('243b5c2d-8ea9-4610-b161-43bc7f4c3a45','Preserve','Person','+97517123456')""")
                )
                if label == "development":
                    await connection.execute(
                        text("""UPDATE user_profiles SET cid='10701005555',full_name='Preserve Person',
                        marital_status='DIVORCED',country='Bhutan',dzongkhag='Sarpang',gewog='Samtenling',village='Samtenthang',organization='GCIT',volunteer_term='1 Year'
                        WHERE user_id='243b5c2d-8ea9-4610-b161-43bc7f4c3a45'""")
                    )
                else:
                    await connection.execute(
                        text("""UPDATE user_profiles SET marital_status='Other',qualification=repeat('x',200)
                        WHERE user_id='243b5c2d-8ea9-4610-b161-43bc7f4c3a45'""")
                    )
            await engine.dispose()
        migrate(SERVER, url)
        engine = create_async_engine(url)
        async with engine.connect() as connection:
            revisions = (
                (
                    await connection.execute(
                        text("SELECT version_num FROM alembic_version")
                    )
                )
                .scalars()
                .all()
            )
            assert revisions == ["20261007_0012"], revisions
            if branch:
                profile = (
                    (
                        await connection.execute(
                            text(
                                "SELECT * FROM user_profiles WHERE user_id='243b5c2d-8ea9-4610-b161-43bc7f4c3a45'"
                            )
                        )
                    )
                    .mappings()
                    .one()
                )
                assert (
                    profile["first_name"] == "Preserve"
                    and profile["phone"] == "+97517123456"
                )
                if label == "development":
                    assert (
                        profile["cid"] == "10701005555"
                        and profile["marital_status"] == "Divorced"
                    )
                    assert profile["country_id"] and profile["location_id"]
                    assert (
                        await connection.scalar(
                            text(
                                "SELECT count(*) FROM organization_memberships WHERE user_id='243b5c2d-8ea9-4610-b161-43bc7f4c3a45'"
                            )
                        )
                        == 1
                    )
                else:
                    assert (
                        profile["marital_status"] == "Other"
                        and len(profile["qualification"]) == 200
                    )
        await engine.dispose()
        migrate(SERVER, url, "20261006_0007", "downgrade")
        migrate(SERVER, url)
        print(
            f"PASS {label}: upgrade, data preservation, integration downgrade/re-upgrade ({name})"
        )
        if label == "fresh":
            (SERVER / ".merge-test.env").write_text(
                "DATABASE_URL=" + url + "\n", encoding="utf-8"
            )
    await admin.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-env", required=True, type=Path)
    asyncio.run(main(parser.parse_args().source_env))
