"""Two administrators acting at once can never leave VMIS without one."""

import asyncio
import os
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.db.models import register_models
from app.modules.audit.models import AuditOutbox
from app.modules.auth.services.security import hash_password
from app.modules.emails.models import EmailJob
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserStatus
from app.modules.users.repositories.administrators import another_administrator_exists
from app.modules.users.services.deletion import delete_own_account
from app.modules.users.services.management import set_user_status
from tests.support.environment import validate_test_database_url
from tests.support.factories import make_user

TEST_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not TEST_URL, reason="Requires migrated disposable PostgreSQL"),
]
PASSWORD = "synthetic-administrator-123"


@pytest.mark.parametrize(
    ("first", "second"),
    [("delete", "delete"), ("deactivate", "deactivate"), ("deactivate", "delete")],
)
async def test_one_administrator_always_remains(first, second):
    assert TEST_URL
    register_models()
    engine = create_async_engine(validate_test_database_url(TEST_URL))
    ids = [uuid.uuid4(), uuid.uuid4()]
    texts = [str(identifier) for identifier in ids]
    try:
        async with AsyncSession(engine) as db:
            assert not await another_administrator_exists(db, ids[0]), (
                "Another administrator in the test database would hide a failure"
            )
            role_id = await db.scalar(select(Role.id).where(Role.code == "ADMIN"))
            password = hash_password(PASSWORD)
            for identifier in ids:
                db.add(
                    make_user(
                        id=identifier,
                        email=f"{identifier.hex}@example.com",
                        username=identifier.hex,
                        password_hash=password,
                    )
                )
            await db.flush()
            db.add_all(
                UserRole(user_id=identifier, role_id=role_id) for identifier in ids
            )
            await db.commit()

        ready = asyncio.Barrier(2)

        async def act(action, actor_id, other_id):
            async with AsyncSession(engine, expire_on_commit=False) as db:
                # Both requests are signed in before either one changes anything.
                actor = await db.get(User, actor_id)
                await ready.wait()
                try:
                    if action == "deactivate":
                        await set_user_status(
                            db, other_id, UserStatus.DEACTIVATED, actor
                        )
                    else:
                        await delete_own_account(
                            db,
                            WorkflowActor(
                                actor_id, frozenset(), frozenset({"ADMIN"}), True
                            ),
                            PASSWORD,
                        )
                    return 200
                except HTTPException as error:
                    return error.status_code

        results = await asyncio.wait_for(
            asyncio.gather(act(first, *ids), act(second, *reversed(ids))), timeout=30
        )
        # The loser is the last administrator, was just removed, or finds the
        # other account already deleted.
        assert results.count(200) == 1
        assert set(results) <= {200, 401, 404, 409}
        async with AsyncSession(engine) as db:
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(User)
                    .where(User.id.in_(ids), User.status == UserStatus.ACTIVE)
                )
                == 1
            )
    finally:
        async with AsyncSession(engine) as db:
            await db.execute(
                delete(EmailJob).where(EmailJob.recipient_user_id.in_(ids))
            )
            for model in (WorkflowEvent, AuditOutbox):
                await db.execute(
                    delete(model).where(model.payload["entity_id"].astext.in_(texts))
                )
            await db.execute(delete(UserRole).where(UserRole.user_id.in_(ids)))
            await db.execute(delete(User).where(User.id.in_(ids)))
            await db.commit()
        await engine.dispose()
