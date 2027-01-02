"""Who may review a submission right now."""

import uuid
from collections import defaultdict
from typing import Any, cast

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.coordinators.services.scope import consent_scope, membership_scope
from app.modules.emails.services.review_candidates import (
    REVIEW_PERMISSIONS,
    review_candidates,
    submission_owner,
)
from app.modules.events.models import (
    Event,
    EventApprovalRequest,
    EventCertificateRequest,
    EventReport,
)
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor, now
from app.modules.organizations.models import (
    OrganizationMembership,
    OrganizationRegistrationRequest,
)
from app.modules.organizations.services.registration import review_scope
from app.modules.permissions.catalog import effective_permissions
from app.modules.permissions.models import Permission
from app.modules.portfolio_records.models import PortfolioRecord
from app.modules.portfolio_records.repositories.portfolio_records import (
    access_scope as record_scope,
)
from app.modules.public_coordinators.models import (
    PublicCoordinatorProfile,
    PublicCoordinatorRevision,
)
from app.modules.reports.models import ProgrammeReport
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.testimonials.models import Testimonial
from app.modules.users.models import User, UserStatus
from app.modules.users.repositories.users import undeleted_user_exists
from app.modules.volunteers.models import VolunteerApplication, VolunteerConsent

ENTITIES = {
    "portfolio_record": PortfolioRecord,
    "organization_request": OrganizationRegistrationRequest,
    "coordinator_application": CoordinatorApplication,
    "volunteer_consent": VolunteerConsent,
    "volunteer_application": VolunteerApplication,
    "organization_membership": OrganizationMembership,
    "event_submission": Event,
    "certificate_request": EventCertificateRequest,
    "event_change": EventApprovalRequest,
    "event_report": EventReport,
    "public_profile": PublicCoordinatorProfile,
    "testimonial": Testimonial,
    "programme_report": ProgrammeReport,
}


async def awaiting_review(db: AsyncSession, entity: Any, psea_version: Any) -> bool:
    """Whether the submission still needs a decision."""
    if psea_version is not None and isinstance(entity, CoordinatorApplication):
        if (
            entity.status != "APPROVED"
            or entity.psea_status != "PENDING"
            or entity.psea_version != psea_version
        ):
            return False
    elif isinstance(entity, Event):
        if entity.status != "PENDING_APPROVAL":
            return False
    elif isinstance(entity, EventCertificateRequest):
        if entity.decision != "PENDING":
            return False
    elif isinstance(entity, EventApprovalRequest):
        # Changes can only be approved while the event is still ahead.
        if entity.status != "PENDING" or not await db.scalar(
            select(Event.id).where(
                Event.id == entity.event_id,
                Event.status == "OPEN",
                Event.start_at > now(),
            )
        ):
            return False
    elif isinstance(entity, EventReport):
        if entity.status != "SUBMITTED":
            return False
    elif isinstance(entity, PublicCoordinatorProfile):
        if not await db.scalar(
            select(PublicCoordinatorRevision.id).where(
                PublicCoordinatorRevision.id == entity.draft_revision_id,
                PublicCoordinatorRevision.status == "PENDING",
            )
        ):
            return False
    elif isinstance(entity, Testimonial):
        if entity.status != "PENDING" or entity.deleted_at is not None:
            return False
    elif isinstance(entity, ProgrammeReport):
        if entity.status != "WITH_DZONGKHAG":
            return False
    elif entity is None or entity.status != "PENDING":
        return False
    return True


async def can_review_submission(
    db: AsyncSession,
    settings: Settings,
    user: User,
    *,
    entity: Any,
    entity_type: str,
    identifier: uuid.UUID,
    owner: uuid.UUID | None,
    psea_version: Any,
    permissions: set[str],
    roles: set[str],
) -> bool:
    """Recheck one candidate against the record's own access rules."""
    uid = user.id
    if entity_type in {"event_report", "programme_report"}:
        return True
    if entity_type in REVIEW_PERMISSIONS:
        from app.modules.permissions.repositories import get_user_permission_codes

        return REVIEW_PERMISSIONS[entity_type] in await get_user_permission_codes(
            db, uid
        )
    if psea_version is not None:
        from app.modules.permissions.repositories import get_user_permission_codes

        if uid == owner or not {
            "coordinators.applications.read_all",
            "coordinators.applications.approve",
        }.issubset(await get_user_permission_codes(db, uid)):
            return False
    actor = WorkflowActor(
        uid,
        frozenset(effective_permissions(permissions)),
        frozenset(roles),
        user.email_verified_at is not None,
    )
    if entity_type == "portfolio_record":
        if not {
            "portfolio_records.read_all",
            "portfolio_records.read_scoped",
        }.intersection(actor.permissions):
            return False
        try:
            if not await db.scalar(
                select(PortfolioRecord.id).where(
                    PortfolioRecord.id == identifier,
                    record_scope(actor),
                )
            ):
                return False
            if not await db.scalar(
                select(PortfolioRecord.id).where(
                    PortfolioRecord.id == identifier,
                    record_scope(actor, review=True),
                )
            ):
                return False
        except HTTPException:
            return False
    elif entity_type == "volunteer_consent":
        if "volunteers.consents.verify" not in actor.permissions or not {
            "volunteers.consents.read_scoped",
            "volunteers.consents.read_all",
        }.intersection(actor.permissions):
            return False
        if not await db.scalar(
            select(VolunteerConsent.id).where(
                VolunteerConsent.id == identifier,
                consent_scope(actor, settings, review=True),
            )
        ):
            return False
    elif entity_type == "organization_membership":
        if not {
            "organizations.memberships.read_scoped",
            "organizations.memberships.review",
        }.issubset(actor.permissions):
            return False
        if not await db.scalar(
            select(OrganizationMembership.id).where(
                OrganizationMembership.id == identifier,
                membership_scope(actor, settings),
            )
        ):
            return False
    elif entity_type == "organization_request":
        try:
            if not {
                "organizations.requests.read_all",
                "organizations.requests.read_scoped",
            }.intersection(actor.permissions):
                return False
            await review_scope(
                db,
                actor,
                settings,
                cast(OrganizationRegistrationRequest, entity),
                "organizations.requests.approve",
            )
        except HTTPException:
            return False
    elif not {
        "coordinators.applications.read_all",
        "coordinators.applications.approve",
    }.issubset(actor.permissions):
        return False
    return True


async def reviewer_page(
    db: AsyncSession,
    event: WorkflowEvent,
    settings: Settings,
    *,
    after: uuid.UUID | None = None,
    limit: int | None = None,
    recipient_id: uuid.UUID | None = None,
) -> tuple[list[User], uuid.UUID | None, bool]:
    from app.modules.onboarding.services.review_policy import effective_settings

    entity_type = event.topic.split(".")[0]
    if entity_type != "portfolio_record":
        settings = await effective_settings(db, settings)
    identifier = uuid.UUID(event.payload["entity_id"])
    entity = cast(
        OrganizationRegistrationRequest
        | CoordinatorApplication
        | VolunteerConsent
        | VolunteerApplication
        | OrganizationMembership
        | PortfolioRecord
        | Event
        | EventCertificateRequest
        | EventApprovalRequest
        | EventReport
        | PublicCoordinatorProfile
        | Testimonial
        | ProgrammeReport
        | None,
        await db.get(ENTITIES[entity_type], identifier),
    )
    psea_version = event.payload.get("psea_version")
    if not await awaiting_review(db, entity, psea_version):
        return [], None, False
    owner = submission_owner(entity)
    if not await db.scalar(select(undeleted_user_exists(owner))):
        return [], None, False
    candidates = await review_candidates(
        db, event, settings, entity, entity_type, owner
    )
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
        if await can_review_submission(
            db,
            settings,
            user,
            entity=entity,
            entity_type=entity_type,
            identifier=identifier,
            owner=owner,
            psea_version=psea_version,
            permissions=permissions[uid],
            roles=roles[uid],
        ):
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
