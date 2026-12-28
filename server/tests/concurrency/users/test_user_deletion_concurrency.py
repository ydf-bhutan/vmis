"""Committed disposable rows exercise competing transactions and row locks."""

import asyncio
import os
import uuid

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.main import app  # noqa: F401 -- register every mapped model
from app.modules.audit.models import AuditOutbox
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserStatus
from app.modules.users.schemas.deletion import UserDelete
from app.modules.users.services.deletion import delete_user

TEST_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        not TEST_URL, reason="Requires a migrated disposable test database"
    ),
]


async def test_concurrent_deletions_are_idempotent_and_audited_once():
    assert TEST_URL
    url = make_url(TEST_URL)
    assert url.host in {"localhost", "127.0.0.1"}
    assert "test" in (url.database or "") or "validation" in (url.database or "")
    engine = create_async_engine(TEST_URL)
    actor_id, target_id, role_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    prefix = f"delete-race-{uuid.uuid4().hex}"
    email = f"{prefix}-target@example.com"
    try:
        async with AsyncSession(engine) as db:
            permission = await db.scalar(
                select(Permission.id).where(Permission.code == "accounts.delete")
            )
            assert permission
            db.add_all(
                [
                    User(
                        id=actor_id,
                        username=prefix,
                        email=f"{prefix}@example.com",
                        password_hash="unused",
                        status=UserStatus.ACTIVE,
                    ),
                    User(
                        id=target_id,
                        username=f"{prefix}-target",
                        email=email,
                        password_hash="unused",
                        status=UserStatus.ACTIVE,
                    ),
                    Role(id=role_id, code=prefix, name=prefix, is_system_role=False),
                ]
            )
            await db.flush()
            db.add_all(
                [
                    UserRole(user_id=actor_id, role_id=role_id),
                    RolePermission(role_id=role_id, permission_id=permission),
                ]
            )
            await db.commit()
        actor = WorkflowActor(
            actor_id, frozenset({"users.delete"}), frozenset({prefix}), False
        )

        async def request():
            async with AsyncSession(engine, expire_on_commit=False) as db:
                await delete_user(
                    db,
                    actor,
                    target_id,
                    UserDelete(
                        confirmation_email=email, reason="Concurrent synthetic deletion"
                    ),
                )

        await asyncio.wait_for(asyncio.gather(request(), request()), timeout=20)
        async with AsyncSession(engine) as db:
            assert (await db.get(User, target_id)).deleted_at is not None
            count = await db.scalar(
                select(func.count())
                .select_from(AuditOutbox)
                .where(
                    AuditOutbox.payload["entity_id"].astext == str(target_id),
                    AuditOutbox.payload["action"].astext == "DELETED",
                )
            )
            assert count == 1
            outbox = await db.scalar(
                select(func.count())
                .select_from(WorkflowEvent)
                .where(
                    WorkflowEvent.topic == "user.DELETED",
                    WorkflowEvent.payload["entity_id"].astext == str(target_id),
                )
            )
            assert outbox == 1
    finally:
        # Only the explicitly created UUIDs are removed, only in a local test DB.
        async with AsyncSession(engine) as db:
            await db.execute(
                delete(WorkflowEvent).where(
                    WorkflowEvent.payload["entity_id"].astext == str(target_id)
                )
            )
            await db.execute(
                delete(AuditOutbox).where(
                    AuditOutbox.payload["entity_id"].astext == str(target_id)
                )
            )
            await db.execute(delete(UserRole).where(UserRole.role_id == role_id))
            await db.execute(
                delete(RolePermission).where(RolePermission.role_id == role_id)
            )
            await db.execute(delete(User).where(User.id == target_id))
            await db.execute(delete(User).where(User.id == actor_id))
            await db.execute(delete(Role).where(Role.id == role_id))
            await db.commit()
        await engine.dispose()
