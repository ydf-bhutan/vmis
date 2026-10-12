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
from app.modules.onboarding.models import WorkflowEvent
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
            Permission.is_active.is_(True),
            or_(UserRole.expires_at.is_(None), UserRole.expires_at > now()),
        )
        .correlate(None)
    )


async def reviewer_page(
    db: AsyncSession,
    event: WorkflowEvent,
    settings: Settings,
    *,
    after: uuid.UUID | None = None,
    limit: int | None = None,
    recipient_id: uuid.UUID | None = None,
) -> tuple[list[User], uuid.UUID | None, bool]:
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
        return [], None, False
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
    candidates_query = (
        select(User.id)
        .where(
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
            User.created_at <= event.created_at,
            candidates,
        )
        .order_by(User.id)
    )
    if after:
        candidates_query = candidates_query.where(User.id > after)
    if recipient_id:
        candidates_query = candidates_query.where(User.id == recipient_id)
    if limit:
        candidates_query = candidates_query.limit(limit)
    candidate_ids = list(await db.scalars(candidates_query))
    if not candidate_ids:
        return [], None, False
    rows = await db.execute(
        select(User, Permission.code, Role.code)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(
            User.status == UserStatus.ACTIVE,
            Role.is_active.is_(True),
            User.id.in_(candidate_ids),
            Permission.is_active.is_(True),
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
    return result, candidate_ids[-1], bool(limit and len(candidate_ids) == limit)


async def reviewers(
    db: AsyncSession,
    event: WorkflowEvent,
    settings: Settings,
    *,
    recipient_id: uuid.UUID | None = None,
) -> list[User]:
    users, _, _ = await reviewer_page(db, event, settings, recipient_id=recipient_id)
    return users


async def dispatch_event(
    db: AsyncSession, event: WorkflowEvent, settings: Settings
) -> int:
    """Compatibility entry point; Notifications now owns all-channel fanout."""
    from app.modules.notifications.services.dispatch import dispatch_event as dispatch

    count, _ = await dispatch(db, event, settings)
    return count


async def dispatch_batch(db: AsyncSession, settings: Settings) -> int:
    from app.modules.notifications.services.dispatch import dispatch_batch as dispatch

    return await dispatch(db, settings)
