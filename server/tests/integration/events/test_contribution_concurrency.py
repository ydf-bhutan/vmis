import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.audit.services.ingestion import drain_batch
from app.modules.event_types.models import EventType
from app.modules.events.models import Event
from app.modules.roles.models import Role, UserRole
from app.modules.service_hours.models import (
    CoordinatorServiceAction,
    CoordinatorServiceContribution,
)
from app.modules.service_hours.schemas.contribution import (
    ContributionReview,
    ContributionSubmission,
    TimeInterval,
)
from app.modules.service_hours.services.contributions import (
    assign_contributor,
    change_contribution,
)
from app.modules.users.models import User


@pytest.mark.asyncio
async def test_concurrent_assignment_and_review(integration_engine):
    event_id, event_type_id, coordinator_id, first_reviewer, second_reviewer = (
        uuid.uuid4() for _ in range(5)
    )
    user_ids = [coordinator_id, first_reviewer, second_reviewer]
    ended = datetime.now(UTC) - timedelta(hours=1)
    async with AsyncSession(integration_engine) as db, db.begin():
        role_id = await db.scalar(
            select(Role.id).where(Role.code == "CLUSTER_COORDINATOR")
        )
        db.add_all(
            User(
                id=uid,
                email=f"{uid}@contributions.example",
                username=str(uid),
                password_hash="unused",
            )
            for uid in user_ids
        )
        db.add(EventType(id=event_type_id, name=f"Contribution test {event_type_id}"))
        await db.flush()
        db.add(UserRole(user_id=coordinator_id, role_id=role_id))
        db.add(
            Event(
                id=event_id,
                title="Contribution concurrency",
                event_type_id=event_type_id,
                created_by_user_id=first_reviewer,
                start_at=ended - timedelta(hours=2),
                end_at=ended,
                registration_closes_at=ended - timedelta(hours=3),
                venue_name="Test venue",
                capacity=10,
                service_hours=2,
                status="COMPLETED",
                published_at=ended - timedelta(days=1),
                completed_at=ended,
            )
        )

    async def assign():
        async with AsyncSession(integration_engine, expire_on_commit=False) as db:
            event = await db.get(Event, event_id, with_for_update=True)
            record = await assign_contributor(db, event, coordinator_id, first_reviewer)
            return record.id

    async def change(actor, data):
        async with AsyncSession(integration_engine, expire_on_commit=False) as db:
            event = await db.get(Event, event_id, with_for_update=True)
            try:
                record = await change_contribution(
                    db, event, coordinator_id, actor, data
                )
            except HTTPException as exc:
                return exc.status_code
            return record.status

    try:
        first, second = await asyncio.gather(assign(), assign())
        assert first == second
        submission = ContributionSubmission(
            version=1,
            description="Facilitated the activity",
            intervals=[TimeInterval(start=ended - timedelta(hours=1), end=ended)],
        )
        assert await change(coordinator_id, submission) == "PENDING"
        decision = ContributionReview(version=2, decision="VERIFIED")
        assert set(
            await asyncio.gather(
                change(first_reviewer, decision), change(second_reviewer, decision)
            )
        ) == {"VERIFIED", 409}
        async with AsyncSession(integration_engine) as db:
            statuses = await db.scalars(
                select(CoordinatorServiceAction.status)
                .where(CoordinatorServiceAction.contribution_id == first)
                .order_by(CoordinatorServiceAction.version)
            )
            assert list(statuses) == ["ASSIGNED", "PENDING", "VERIFIED"]
            staged = (
                await db.scalars(
                    select(AuditOutbox.id).where(
                        AuditOutbox.payload["entity_id"].astext == str(first)
                    )
                )
            ).all()
            assert len(staged) == 3
            assert not (
                await db.scalars(select(AuditLog.id).where(AuditLog.entity_id == first))
            ).all()
            await db.commit()
            await drain_batch(db)
            assert set(
                await db.scalars(select(AuditLog.action).where(AuditLog.id.in_(staged)))
            ) == {
                "CONTRIBUTOR_ASSIGNED",
                "CONTRIBUTION_SUBMITTED",
                "CONTRIBUTION_VERIFIED",
            }
    finally:
        async with AsyncSession(integration_engine) as db, db.begin():
            records = select(CoordinatorServiceContribution.id).where(
                CoordinatorServiceContribution.event_id == event_id
            )
            await db.execute(
                delete(AuditOutbox).where(
                    AuditOutbox.payload["target_snapshot"]["event_id"].astext
                    == str(event_id)
                )
            )
            await db.execute(delete(AuditLog).where(AuditLog.entity_id.in_(records)))
            await db.execute(
                delete(CoordinatorServiceAction).where(
                    CoordinatorServiceAction.contribution_id.in_(records)
                )
            )
            await db.execute(
                delete(CoordinatorServiceContribution).where(
                    CoordinatorServiceContribution.event_id == event_id
                )
            )
            await db.execute(delete(Event).where(Event.id == event_id))
            await db.execute(delete(EventType).where(EventType.id == event_type_id))
            await db.execute(delete(UserRole).where(UserRole.user_id == coordinator_id))
            await db.execute(delete(User).where(User.id.in_(user_ids)))
