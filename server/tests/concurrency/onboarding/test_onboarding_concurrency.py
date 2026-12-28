"""Approval serialization through independent PostgreSQL connections."""

import asyncio
import os
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.modules.audit.models import AuditOutbox
from app.modules.coordinators.models import (
    CoordinatorApplication,
    CoordinatorApplicationAction,
    OrganizationCoordinatorAssignment,
)
from app.modules.coordinators.services.applications import review
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor, now
from app.modules.organizations.models import Organization, OrganizationType
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserStatus

TEST_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not TEST_URL, reason="Requires disposable migrated PostgreSQL"),
]


async def test_concurrent_approval_creates_exactly_one_role_assignment_and_history():
    assert TEST_URL
    name = make_url(TEST_URL).database or ""
    assert "validation" in name or "test" in name
    engine = create_async_engine(TEST_URL)
    reviewer, applicant, org_id, type_id, application_id = [
        uuid.uuid4() for _ in range(5)
    ]
    interest_id, certificate_id = uuid.uuid4(), uuid.uuid4()
    role_id = None
    created_role = False
    actor = WorkflowActor(
        reviewer,
        frozenset({"coordinators.applications.approve"}),
        frozenset({"ADMIN"}),
        True,
    )
    settings = get_settings()
    try:
        async with AsyncSession(engine, expire_on_commit=False) as db:
            role = await db.scalar(
                select(Role).where(Role.code == "CLUSTER_COORDINATOR")
            )
            if role is None:
                role = Role(code="CLUSTER_COORDINATOR", name="Cluster Coordinator")
                db.add(role)
                await db.flush()
                created_role = True
            role_id = role.id
            for uid in [reviewer, applicant]:
                db.add(
                    User(
                        id=uid,
                        email=f"concurrent-onboarding-{uid}@example.com",
                        username=f"qa-{uid}",
                        password_hash="test-not-for-login",
                        status=UserStatus.ACTIVE,
                        email_verified_at=now(),
                    )
                )
            db.add(
                OrganizationType(
                    id=type_id, code=f"QA_{type_id.hex.upper()}", name="QA only"
                )
            )
            await db.flush()
            db.add(
                Organization(
                    id=org_id,
                    organization_type_id=type_id,
                    name=f"Concurrent QA {org_id}",
                    status="ACTIVE",
                )
            )
            await db.flush()
            for file_id in (interest_id, certificate_id):
                db.add(
                    File(
                        id=file_id,
                        bucket="synthetic",
                        object_key=f"approval-race/{file_id}",
                        original_filename="evidence.pdf",
                        mime_type="application/pdf",
                        detected_mime_type="application/pdf",
                        size_bytes=100,
                        status=FileStatus.READY,
                        verified_at=now(),
                        is_temporary=False,
                        purpose="COORDINATOR_DOCUMENT",
                        uploaded_by_user_id=applicant,
                    )
                )
            await db.flush()
            db.add(
                CoordinatorApplication(
                    id=application_id,
                    applicant_user_id=applicant,
                    application_type="ORGANIZATION",
                    organization_id=org_id,
                    supporting_file_id=interest_id,
                    designation="Coordinator",
                    reason="Concurrency QA",
                    status="PENDING",
                    submitted_at=now(),
                )
            )
            await db.commit()

        async def approve():
            async with AsyncSession(engine, expire_on_commit=False) as db:
                try:
                    result = await review(
                        db, actor, settings, application_id, "APPROVED", None
                    )
                    return result.status
                except HTTPException as exc:
                    return exc.status_code

        assert sorted(await asyncio.gather(approve(), approve()), key=str) == [
            409,
            "APPROVED",
        ]
        async with AsyncSession(engine) as db:
            for model, predicate in [
                (
                    OrganizationCoordinatorAssignment,
                    OrganizationCoordinatorAssignment.source_application_id
                    == application_id,
                ),
                (
                    UserRole,
                    (UserRole.user_id == applicant) & (UserRole.role_id == role_id),
                ),
                (
                    CoordinatorApplicationAction,
                    (CoordinatorApplicationAction.application_id == application_id)
                    & (CoordinatorApplicationAction.action == "APPROVED"),
                ),
                (
                    AuditOutbox,
                    (AuditOutbox.payload["entity_id"].astext == str(application_id))
                    & (AuditOutbox.payload["action"].astext == "APPROVED"),
                ),
            ]:
                assert (
                    await db.scalar(
                        select(func.count()).select_from(model).where(predicate)
                    )
                    == 1
                )
    finally:
        async with AsyncSession(engine) as db:
            await db.execute(
                delete(WorkflowEvent).where(
                    WorkflowEvent.recipient_user_id.in_([reviewer, applicant])
                )
            )
            await db.execute(
                delete(AuditOutbox).where(
                    AuditOutbox.payload["actor_user_id"].astext == str(reviewer)
                )
            )
            await db.execute(
                delete(CoordinatorApplicationAction).where(
                    CoordinatorApplicationAction.application_id == application_id
                )
            )
            await db.execute(
                delete(OrganizationCoordinatorAssignment).where(
                    OrganizationCoordinatorAssignment.organization_id == org_id
                )
            )
            await db.execute(
                delete(CoordinatorApplication).where(
                    CoordinatorApplication.id == application_id
                )
            )
            await db.execute(
                delete(File).where(File.id.in_((interest_id, certificate_id)))
            )
            await db.execute(delete(Organization).where(Organization.id == org_id))
            await db.execute(
                delete(OrganizationType).where(OrganizationType.id == type_id)
            )
            await db.execute(
                delete(UserRole).where(UserRole.user_id.in_([reviewer, applicant]))
            )
            await db.execute(delete(User).where(User.id.in_([reviewer, applicant])))
            if created_role:
                await db.execute(delete(Role).where(Role.id == role_id))
            await db.commit()
        await engine.dispose()
