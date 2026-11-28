"""Existing long-token challenges are retired without losing account records."""

import importlib.util
import uuid
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text

pytestmark = pytest.mark.asyncio


async def test_migration_retires_old_challenges_and_refuses_unsafe_credential_rollback(
    db_session,
):
    path = (
        Path(__file__).resolve().parents[3]
        / "alembic/versions/20261030_0052_secure_email_otp.py"
    )
    spec = importlib.util.spec_from_file_location("secure_email_otp", path)
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    def exercise(db):
        connection = db.connection()
        identifier = uuid.uuid4()
        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
            connection.execute(
                text(
                    "INSERT INTO users (id,email,username,password_hash,status,failed_login_attempts) VALUES (:id,:email,:username,'unused','ACTIVE',0)"
                ),
                {
                    "id": identifier,
                    "email": f"{identifier}@example.com",
                    "username": identifier.hex,
                },
            )
            for digest in ("0" * 64, "1" * 64):
                connection.execute(
                    text(
                        "INSERT INTO email_verifications (id,user_id,email,token_hash,expires_at) VALUES (:id,:user,:email,:digest,now()+interval '1 hour')"
                    ),
                    {
                        "id": uuid.uuid4(),
                        "user": identifier,
                        "email": f"{identifier}@example.com",
                        "digest": digest,
                    },
                )
            connection.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
            migration.upgrade()
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM email_verifications WHERE user_id=:id AND consumed_at IS NOT NULL AND failed_attempts=0"
                    ),
                    {"id": identifier},
                )
                == 2
            )
            assert (
                connection.scalar(
                    text("SELECT auth_version FROM users WHERE id=:id"),
                    {"id": identifier},
                )
                == 0
            )
            connection.execute(
                text("UPDATE users SET auth_version=1 WHERE id=:id"), {"id": identifier}
            )
            with pytest.raises(RuntimeError, match="rotated account credentials"):
                migration.downgrade()
            assert (
                connection.scalar(
                    text("SELECT auth_version FROM users WHERE id=:id"),
                    {"id": identifier},
                )
                == 1
            )

    await db_session.run_sync(exercise)
