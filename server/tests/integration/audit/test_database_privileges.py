"""PostgreSQL refuses audit history writes from anything but the audit worker."""

import uuid

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from app.db.audit_privileges import (
    APP_ROLE,
    AUDIT_ROLE,
    apply_privileges,
    privilege_problems,
    runtime_roles_exist,
)
from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.audit.services.capture import capture
from app.modules.audit.services.ingestion import drain_batch
from app.modules.audit.services.retention import POLICY_ID

pytestmark = [pytest.mark.asyncio, pytest.mark.database]


async def create_roles(connection: AsyncConnection) -> None:
    """Roles are cluster-wide, so the caller's rollback must remove them."""
    for role in (APP_ROLE, AUDIT_ROLE):
        if not await connection.scalar(
            text("SELECT 1 FROM pg_roles WHERE rolname = :role"), {"role": role}
        ):
            await connection.execute(text(f"CREATE ROLE {role}"))


async def refused(connection: AsyncConnection, statement: str) -> None:
    with pytest.raises(DBAPIError) as failure:
        async with connection.begin_nested():
            await connection.execute(text(statement))
    assert getattr(failure.value.orig, "sqlstate", None) == "42501", statement


async def test_application_stages_events_and_only_the_worker_records_them(db_session):
    connection = await db_session.connection()
    await create_roles(connection)
    assert await apply_privileges(connection)
    assert await privilege_problems(connection) == []

    await connection.execute(text(f"SET LOCAL ROLE {APP_ROLE}"))
    await connection.execute(text("SELECT 1 FROM event_reporting_dzongkhags LIMIT 1"))
    marker = uuid.uuid4().hex.upper()
    await capture(
        db_session,
        actor_user_id=None,
        system_name="Privilege test",
        action=marker,
        entity_type="audit_log_settings",
        entity_id=POLICY_ID,
        changes={},
    )
    await db_session.flush()
    assert await db_session.scalar(
        select(AuditOutbox.id).where(AuditOutbox.payload["action"].astext == marker)
    )
    for statement in (
        "INSERT INTO audit_logs (id) VALUES (gen_random_uuid())",
        "UPDATE audit_logs SET action = 'CHANGED'",
        "DELETE FROM audit_logs",
        "TRUNCATE audit_logs",
        "UPDATE audit_outbox SET attempts = 0",
        "DELETE FROM audit_outbox",
        "UPDATE alembic_version SET version_num = 'x'",
        "ALTER TABLE audit_logs DISABLE TRIGGER ALL",
    ):
        await refused(connection, statement)

    await connection.execute(text(f"SET LOCAL ROLE {AUDIT_ROLE}"))
    async with AsyncSession(
        bind=connection, join_transaction_mode="create_savepoint"
    ) as worker:
        await drain_batch(worker)
    assert await connection.scalar(select(AuditLog.id).where(AuditLog.action == marker))
    for statement in (
        "UPDATE audit_logs SET action = 'CHANGED'",
        "TRUNCATE audit_logs",
        "SELECT 1 FROM users",
    ):
        await refused(connection, statement)
    await connection.execute(text("RESET ROLE"))


async def test_check_reports_drift_and_unsafe_roles(db_session):
    connection = await db_session.connection()
    await create_roles(connection)
    await apply_privileges(connection)
    await connection.execute(text(f"GRANT DELETE ON audit_logs TO {APP_ROLE}"))
    await connection.execute(text("GRANT UPDATE ON audit_logs TO PUBLIC"))
    assert await privilege_problems(connection) == [
        "vmis_app has DELETE on audit_logs",
        "vmis_app has UPDATE on audit_logs",
        "vmis_audit has UPDATE on audit_logs",
    ]
    await connection.execute(text(f"GRANT {AUDIT_ROLE} TO {APP_ROLE}"))
    with pytest.raises(SystemExit, match="vmis_app must not have elevated"):
        await runtime_roles_exist(connection)
