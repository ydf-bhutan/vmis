"""Independent committed sessions prove quota and decision serialization."""

import asyncio
import os
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import String, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.modules.audit.models import AuditOutbox
from app.modules.files.models import File
from app.modules.files.services import FileService
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor, now
from app.modules.portfolio_records.models import (
    AchievementCategory,
    PortfolioRecord,
    PortfolioRecordAction,
    PortfolioReviewPolicy,
)
from app.modules.portfolio_records.schemas.portfolio_record import (
    CreateSubmission,
    Decision,
    ReviewPoliciesUpdate,
)
from app.modules.portfolio_records.services import policy as review_policy
from app.modules.portfolio_records.services.portfolio_records import create, decide
from app.modules.users.models import User, UserStatus
from tests.support.environment import validate_test_database_url

TARGET = os.environ.get("TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not TARGET, reason="Requires isolated PostgreSQL"),
]


async def test_competing_policy_edits_do_not_overwrite_each_other():
    assert TARGET
    engine = create_async_engine(validate_test_database_url(TARGET))
    admin_id = uuid.uuid4()
    actor = WorkflowActor(
        admin_id,
        frozenset({"portfolio_records.settings.update"}),
        frozenset({"ADMIN"}),
        True,
    )
    backups = []
    existing_events = set()
    try:
        async with AsyncSession(engine, expire_on_commit=False) as db:
            backups = [
                dict(row)
                for row in (
                    await db.execute(select(PortfolioReviewPolicy.__table__))
                ).mappings()
            ]
            existing_events = set(
                await db.scalars(
                    select(WorkflowEvent.id).where(
                        WorkflowEvent.topic == "portfolio_review_policy.UPDATED"
                    )
                )
            )
            db.add(
                User(
                    id=admin_id,
                    email=f"policy-race-{admin_id}@example.com",
                    username=f"policy-race-{admin_id}",
                    password_hash="synthetic",
                    status=UserStatus.ACTIVE,
                )
            )
            await db.commit()
            current = await review_policy.read(db)

        async def edit(kind):
            data = {
                "policies": [
                    p.model_dump(exclude={"updated_at"}) for p in current.policies
                ]
            }
            for entry in data["policies"]:
                if entry["kind"] == kind:
                    entry["verification_required"] = False
            async with AsyncSession(engine, expire_on_commit=False) as db:
                try:
                    await review_policy.update(
                        db, actor, ReviewPoliciesUpdate.model_validate(data)
                    )
                    return "saved"
                except HTTPException as error:
                    return error.status_code

        results = await asyncio.wait_for(
            asyncio.gather(edit("SKILL"), edit("ACHIEVEMENT")), 15
        )
        assert results.count("saved") == 1 and results.count(409) == 1
        async with AsyncSession(engine) as db:
            latest = await review_policy.read(db)
            assert sum(p.verification_required for p in latest.policies) == 1
            assert sorted(p.version for p in latest.policies) == [1, 2]
    finally:
        async with AsyncSession(engine) as db:
            for row in backups:
                await db.execute(
                    update(PortfolioReviewPolicy)
                    .where(PortfolioReviewPolicy.kind == row["kind"])
                    .values(**{k: v for k, v in row.items() if k != "kind"})
                )
            await db.execute(
                delete(AuditOutbox).where(
                    AuditOutbox.payload["actor_user_id"].astext == str(admin_id)
                )
            )
            new_events = (
                set(
                    await db.scalars(
                        select(WorkflowEvent.id).where(
                            WorkflowEvent.topic == "portfolio_review_policy.UPDATED"
                        )
                    )
                )
                - existing_events
            )
            if new_events:
                await db.execute(
                    delete(WorkflowEvent).where(WorkflowEvent.id.in_(new_events))
                )
            await db.execute(delete(User).where(User.id == admin_id))
            await db.commit()
        await engine.dispose()


async def test_quota_and_review_decisions_are_atomic_across_sessions():
    assert TARGET
    engine = create_async_engine(validate_test_database_url(TARGET))
    owner, reviewer, category_id, file_id = [uuid.uuid4() for _ in range(4)]
    actor = WorkflowActor(
        owner,
        frozenset({"portfolio_records.manage_own", "files.view_own"}),
        frozenset({"VOLUNTEER"}),
        True,
    )
    admin = WorkflowActor(
        reviewer,
        frozenset({"portfolio_records.read_all", "portfolio_records.review_all"}),
        frozenset({"ADMIN"}),
        True,
    )
    try:
        async with AsyncSession(engine) as db:
            for uid in (owner, reviewer):
                db.add(
                    User(
                        id=uid,
                        email=f"evidence-race-{uid}@example.com",
                        username=f"race-{uid}",
                        password_hash="synthetic",
                        status=UserStatus.ACTIVE,
                        email_verified_at=now(),
                    )
                )
            db.add(
                AchievementCategory(
                    id=category_id, name=f"Race-{category_id}", entry_limit=1
                )
            )
            await db.flush()
            db.add(
                File(
                    id=file_id,
                    bucket="synthetic",
                    object_key=f"race/{file_id}",
                    original_filename="evidence.pdf",
                    mime_type="application/pdf",
                    detected_mime_type="application/pdf",
                    size_bytes=100,
                    status="READY",
                    scan_status="NOT_CONFIGURED",
                    verified_at=now(),
                    is_temporary=False,
                    purpose="PORTFOLIO_EVIDENCE",
                    uploaded_by_user_id=owner,
                )
            )
            await db.commit()

        async def submit_one(title):
            async with AsyncSession(engine, expire_on_commit=False) as db:
                try:
                    row = await create(
                        db,
                        actor,
                        CreateSubmission(
                            kind="ACHIEVEMENT",
                            category_id=category_id,
                            title=title,
                            issuer="Academy",
                            achieved_on="2025-01-01",
                            document_file_id=file_id,
                            request_id=uuid.uuid4(),
                        ),
                        FileService(db, get_settings()),
                    )
                    return row.id
                except HTTPException as e:
                    return e.status_code

        outcomes = await asyncio.wait_for(
            asyncio.gather(submit_one("First"), submit_one("Second")), 15
        )
        assert outcomes.count(409) == 1
        record_id = next(value for value in outcomes if isinstance(value, uuid.UUID))

        async def review_one(action):
            async with AsyncSession(engine, expire_on_commit=False) as db:
                try:
                    return (
                        await decide(
                            db,
                            admin,
                            record_id,
                            Decision(
                                version=1,
                                action=action,
                                comment="Reviewed the submitted evidence",
                            ),
                        )
                    ).status
                except HTTPException as e:
                    return e.status_code

        decisions = await asyncio.wait_for(
            asyncio.gather(review_one("approve"), review_one("reject")), 15
        )
        assert decisions.count(409) == 1
        assert len(set(decisions) & {"APPROVED", "REJECTED"}) == 1
        async with AsyncSession(engine) as db:
            record = await db.get(PortfolioRecord, record_id)
            assert record.version == 2
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(PortfolioRecordAction)
                    .where(PortfolioRecordAction.record_id == record_id)
                )
                == 2
            )
    finally:
        async with AsyncSession(engine) as db:
            ids = select(PortfolioRecord.id).where(PortfolioRecord.user_id == owner)
            await db.execute(
                delete(PortfolioRecordAction).where(
                    PortfolioRecordAction.record_id.in_(ids)
                )
            )
            await db.execute(
                delete(WorkflowEvent).where(
                    WorkflowEvent.payload["entity_id"].astext.in_(
                        select(PortfolioRecord.id.cast(String)).where(
                            PortfolioRecord.user_id == owner
                        )
                    )
                )
            )
            await db.execute(
                delete(AuditOutbox).where(
                    AuditOutbox.payload["actor_user_id"].astext.in_(
                        [str(owner), str(reviewer)]
                    )
                )
            )
            await db.execute(
                delete(PortfolioRecord).where(PortfolioRecord.user_id == owner)
            )
            await db.execute(delete(File).where(File.id == file_id))
            await db.execute(
                delete(AchievementCategory).where(AchievementCategory.id == category_id)
            )
            await db.execute(delete(User).where(User.id.in_([owner, reviewer])))
            await db.commit()
        await engine.dispose()
