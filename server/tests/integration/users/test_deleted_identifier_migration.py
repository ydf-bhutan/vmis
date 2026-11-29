"""Run identifier-index upgrade/downgrade inside disposable rollback boundaries."""

import importlib.util
import uuid
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, select, text

from app.modules.onboarding.services.common import now
from app.modules.users.models import User, UserStatus

pytestmark = pytest.mark.asyncio


@pytest.mark.parametrize("reused_field", ["email", "username"])
async def test_existing_deleted_identities_are_released_and_unsafe_downgrade_is_refused(
    db_session, reused_field
):
    path = (
        Path(__file__).resolve().parents[3]
        / "alembic/versions/20261030_0051_reuse_deleted_account_identifiers.py"
    )
    spec = importlib.util.spec_from_file_location("reuse_deleted_identifiers", path)
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    def exercise(db):
        connection = db.connection()
        with Operations.context(MigrationContext.configure(connection)):
            # A safe round trip restores the original indexes on a database
            # with no reused identifiers; all DDL rolls back after this test.
            migration.downgrade()
            old_indexes = {
                row["name"]: row for row in inspect(connection).get_indexes("users")
            }
            assert old_indexes["ix_users_email"]["unique"]
            actor_id, original_id, replacement_id = (
                uuid.uuid4(),
                uuid.uuid4(),
                uuid.uuid4(),
            )
            db.add(
                User(
                    id=actor_id,
                    email=f"{actor_id}@example.com",
                    username=actor_id.hex,
                    password_hash="unused",
                    status=UserStatus.ACTIVE,
                )
            )
            db.flush()
            identity = {
                "email": f"{original_id}@example.com",
                "username": original_id.hex,
            }
            db.add(
                User(
                    id=original_id,
                    **identity,
                    password_hash="unused",
                    status=UserStatus.DEACTIVATED,
                    deleted_at=now(),
                    deleted_by_user_id=actor_id,
                    deletion_reason="Synthetic retained account",
                )
            )
            db.flush()
            connection.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
            migration.upgrade()
            retained = db.get(User, original_id)
            assert retained.email == identity["email"]
            assert retained.username == identity["username"]
            replacement = {
                "email": f"{replacement_id}@example.com",
                "username": replacement_id.hex,
            }
            replacement[reused_field] = identity[reused_field].upper()
            db.add(
                User(
                    id=replacement_id,
                    **replacement,
                    password_hash="unused",
                    status=UserStatus.ACTIVE,
                )
            )
            db.flush()
            connection.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
            indexes = {
                row["name"]: row for row in inspect(connection).get_indexes("users")
            }
            for field in ("email", "username"):
                assert not indexes[f"ix_users_{field}"]["unique"]
                partial = indexes[f"uq_users_{field}_lower"]
                assert partial["unique"]
                assert "deleted_at IS NULL" in str(
                    partial["dialect_options"]["postgresql_where"]
                )
            with pytest.raises(
                RuntimeError, match="retained accounts share login identifiers"
            ):
                migration.downgrade()
            assert set(
                db.scalars(
                    select(User.id).where(User.id.in_([original_id, replacement_id]))
                )
            ) == {original_id, replacement_id}
            # A refused downgrade has not removed or weakened the live indexes.
            assert {
                row["name"]: row for row in inspect(connection).get_indexes("users")
            } == indexes

    await db_session.run_sync(exercise)
