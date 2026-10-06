import uuid
from collections import defaultdict
from typing import cast

from fastapi import HTTPException
from sqlalchemy import false, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.services.scope import consent_scope, live_assignment
from app.modules.emails.schemas import EmailEnqueue
from app.modules.emails.services.queue import EmailService
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor, now
from app.modules.organizations.models import (
    OrganizationMembership,
    OrganizationRegistrationRequest,
)
from app.modules.organizations.services.registration import review_scope
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserStatus
from app.modules.volunteers.models import VolunteerConsent

ENTITIES = {
    "organization_request": OrganizationRegistrationRequest,
    "coordinator_application": CoordinatorApplication,
    "volunteer_consent": VolunteerConsent,
    "organization_membership": OrganizationMembership,
}
NOTIFY_ACTIONS = {
    "SUBMITTED",
    "RESUBMITTED",
    "APPROVED",
    "VERIFIED",
    "REVISION_REQUESTED",
    "REJECTED",
    "CANCELLED",
}


def permission_users(code: str):
    return (
        select(UserRole.user_id)
        .join(Role)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(
            Role.is_active.is_(True),
            Permission.code == code,
            or_(UserRole.expires_at.is_(None), UserRole.expires_at > now()),
        )
        .correlate(None)
    )


async def reviewers(
    db: AsyncSession, event: WorkflowEvent, settings: Settings
) -> list[User]:
    entity_type = event.topic.split(".")[0]
    identifier = uuid.UUID(event.payload["entity_id"])
    entity = cast(
        OrganizationRegistrationRequest
        | CoordinatorApplication
        | VolunteerConsent
        | OrganizationMembership
        | None,
        await db.get(ENTITIES[entity_type], identifier),
    )
    if entity is None or entity.status != "PENDING":
        return []
    if entity_type == "volunteer_consent":
        candidates = or_(
            User.id.in_(permission_users("volunteers.consents.admin_override")),
            User.id.in_(
                select(OCA.user_id).where(
                    OCA.organization_id
                    == cast(VolunteerConsent, entity).organization_id,
                    live_assignment(OCA),
                )
            ),
            User.id.in_(select(ACA.user_id).where(live_assignment(ACA)))
            if settings.onboarding_consent_fallback == "ADMIN_AND_AREA"
            else false(),
        )
    elif entity_type == "organization_request":
        candidates = or_(
            User.id.in_(permission_users("organizations.requests.review")),
            User.id.in_(select(ACA.user_id).where(live_assignment(ACA)))
            if settings.onboarding_area_can_review_organizations
            else false(),
        )
    else:
        candidates = User.id.in_(permission_users("coordinators.applications.approve"))
    rows = await db.execute(
        select(User, Permission.code, Role.code)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(
            User.status == UserStatus.ACTIVE,
            Role.is_active.is_(True),
            candidates,
            or_(UserRole.expires_at.is_(None), UserRole.expires_at > now()),
        )
    )
    users, permissions, roles = {}, defaultdict(set), defaultdict(set)
    for user, permission, role in rows:
        users[user.id] = user
        permissions[user.id].add(permission)
        roles[user.id].add(role)
    result = []
    for uid, user in users.items():
        actor = WorkflowActor(
            uid,
            frozenset(permissions[uid]),
            frozenset(roles[uid]),
            user.email_verified_at is not None,
        )
        if entity_type == "volunteer_consent":
            if "volunteers.consents.verify" not in actor.permissions or not {
                "volunteers.consents.read_scoped",
                "volunteers.consents.read_all",
            }.intersection(actor.permissions):
                continue
            if not await db.scalar(
                select(VolunteerConsent.id).where(
                    VolunteerConsent.id == identifier,
                    consent_scope(actor, settings, review=True),
                )
            ):
                continue
        elif entity_type == "organization_request":
            try:
                if not {
                    "organizations.requests.read_all",
                    "organizations.requests.read_scoped",
                }.intersection(actor.permissions):
                    continue
                await review_scope(
                    db,
                    actor,
                    settings,
                    cast(OrganizationRegistrationRequest, entity),
                    "organizations.requests.approve",
                )
            except HTTPException:
                continue
        elif not {
            "coordinators.applications.read_all",
            "coordinators.applications.approve",
        }.issubset(actor.permissions):
            continue
        result.append(user)
    return result


async def dispatch_event(
    db: AsyncSession, event: WorkflowEvent, settings: Settings
) -> int:
    service = EmailService(db)
    if event.topic == "email.VERIFICATION_REQUESTED":
        challenge = await db.get(
            EmailVerification, uuid.UUID(event.payload["verification_id"])
        )
        user = await db.get(User, challenge.user_id) if challenge else None
        if (
            not challenge
            or not user
            or user.status != UserStatus.ACTIVE
            or user.email_verified_at
            or user.email != challenge.email
            or challenge.consumed_at
            or challenge.expires_at <= now()
        ):
            return 0
        await service.enqueue(
            EmailEnqueue(
                recipient_email=user.email,
                recipient_user_id=user.id,
                workflow_event_id=event.id,
                template_name="EMAIL_VERIFICATION",
                context={"verification_id": str(challenge.id), "user_id": str(user.id)},
                idempotency_key=f"event:{event.id}:user:{user.id}",
            )
        )
        return 1
    entity_type, _, action = event.topic.partition(".")
    if entity_type not in ENTITIES or action not in NOTIFY_ACTIONS | {
        "REVIEW_REQUIRED"
    }:
        return 0
    if action == "REVIEW_REQUIRED":
        if entity_type == "organization_membership":
            return 0
        recipients = await reviewers(db, event, settings)
    else:
        user = (
            await db.get(User, event.recipient_user_id)
            if event.recipient_user_id
            else None
        )
        recipients = [user] if user and user.status == UserStatus.ACTIVE else []
    for user in recipients:
        await service.enqueue(
            EmailEnqueue(
                recipient_email=user.email,
                recipient_user_id=user.id,
                workflow_event_id=event.id,
                template_name="WORKFLOW_NOTIFICATION",
                context={"event_id": str(event.id)},
                idempotency_key=f"event:{event.id}:user:{user.id}",
            )
        )
    return len(recipients)


async def dispatch_batch(db: AsyncSession, settings: Settings) -> int:
    events = list(
        await db.scalars(
            select(WorkflowEvent)
            .where(WorkflowEvent.processed_at.is_(None))
            .order_by(WorkflowEvent.created_at, WorkflowEvent.id)
            .limit(settings.email_worker_batch_size)
            .with_for_update(skip_locked=True)
        )
    )
    for event in events:
        try:
            async with db.begin_nested():
                count = await dispatch_event(db, event, settings)
            event.dispatch_status = "QUEUED" if count else "IGNORED"
        except (ValueError, KeyError, TypeError):
            event.dispatch_status, event.dispatch_error_code = "FAILED", "INVALID_EVENT"
        event.processed_at = now()
    await db.commit()
    return len(events)
