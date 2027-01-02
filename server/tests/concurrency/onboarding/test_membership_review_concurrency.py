"""Independent sessions must commit only one decision for a request version."""

import asyncio
import os
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.audit.services.ingestion import drain_batch
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor, now
from app.modules.organizations.models import (
    MembershipAction,
    Organization,
    OrganizationMembership,
    OrganizationType,
)
from app.modules.organizations.services.memberships import review
from app.modules.users.models import User, UserStatus
from tests.support.environment import validate_test_database_url

TARGET = os.environ.get("TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not TARGET, reason="Requires disposable PostgreSQL"),
]


async def test_competing_membership_decisions_commit_one_history_and_outbox_event():
    assert TARGET
    engine = create_async_engine(validate_test_database_url(TARGET))
    reviewer, applicant, org_id, type_id, membership_id = [
        uuid.uuid4() for _ in range(5)
    ]
    actor = WorkflowActor(
        reviewer,
        frozenset(
            {"organizations.memberships.manage", "organizations.memberships.review"}
        ),
        frozenset({"ADMIN"}),
        True,
    )
    try:
        async with AsyncSession(engine) as db:
            for identifier in [reviewer, applicant]:
                db.add(
                    User(
                        id=identifier,
                        email=f"membership-race-{identifier}@example.test",
                        username=f"race-{identifier}",
                        password_hash="test-not-for-login",
                        status=UserStatus.ACTIVE,
                        email_verified_at=now(),
                    )
                )
            db.add(
                OrganizationType(
                    id=type_id,
                    code=f"RACE_{type_id.hex.upper()}",
                    name="Concurrency test",
                )
            )
            await db.flush()
            db.add(
                Organization(
                    id=org_id,
                    organization_type_id=type_id,
                    name="Membership concurrency fixture",
                    status="ACTIVE",
                )
            )
            await db.flush()
            db.add(
                OrganizationMembership(
                    id=membership_id,
                    user_id=applicant,
                    organization_id=org_id,
                    status="PENDING",
                    version=1,
                )
            )
            await db.commit()

        async def decide(target: str):
            async with AsyncSession(engine, expire_on_commit=False) as db:
                try:
                    result = await review(
                        db,
                        actor,
                        get_settings(),
                        membership_id,
                        target,
                        "<p>Recorded review decision.</p>",
                        1,
                    )
                    return result.status
                except HTTPException as error:
                    return error.status_code

        outcomes = await asyncio.wait_for(
            asyncio.gather(decide("ACTIVE"), decide("REJECTED")), timeout=15
        )
        assert outcomes.count(409) == 1
        assert (
            len([result for result in outcomes if result in {"ACTIVE", "REJECTED"}])
            == 1
        )
        async with AsyncSession(engine) as db:
            row = await db.get(OrganizationMembership, membership_id)
            assert row.version == 2
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(MembershipAction)
                    .where(MembershipAction.membership_id == membership_id)
                )
                == 1
            )
            queued = (
                await db.scalars(
                    select(AuditOutbox.id).where(
                        AuditOutbox.payload["entity_id"].astext == str(membership_id)
                    )
                )
            ).all()
            assert len(queued) == 1
            assert await db.get(AuditLog, queued[0]) is None
            await db.commit()
            await drain_batch(db)
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(AuditLog)
                    .where(AuditLog.entity_id == membership_id)
                )
                == 1
            )
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(WorkflowEvent)
                    .where(
                        WorkflowEvent.payload["entity_id"].astext == str(membership_id)
                    )
                )
                == 1
            )
    finally:
        async with AsyncSession(engine) as db:
            await db.execute(
                delete(WorkflowEvent).where(
                    WorkflowEvent.payload["entity_id"].astext == str(membership_id)
                )
            )
            await db.execute(
                delete(AuditLog).where(AuditLog.entity_id == membership_id)
            )
            await db.execute(
                delete(AuditOutbox).where(
                    AuditOutbox.payload["entity_id"].astext == str(membership_id)
                )
            )
            await db.execute(
                delete(MembershipAction).where(
                    MembershipAction.membership_id == membership_id
                )
            )
            await db.execute(
                delete(OrganizationMembership).where(
                    OrganizationMembership.id == membership_id
                )
            )
            await db.execute(delete(Organization).where(Organization.id == org_id))
            await db.execute(
                delete(OrganizationType).where(OrganizationType.id == type_id)
            )
            await db.execute(delete(User).where(User.id.in_([reviewer, applicant])))
            await db.commit()
        await engine.dispose()
