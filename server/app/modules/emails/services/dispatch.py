import uuid
from collections import defaultdict
from typing import cast

from fastapi import HTTPException
from sqlalchemy import false, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.core.config import Settings
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.services.scope import (
    consent_scope,
    live_assignment,
    membership_scope,
    role_exists,
)
from app.modules.events.models import (
    Event,
    EventApprovalRequest,
    EventCertificateRequest,
    EventReport,
)
from app.modules.locations.repositories.location_repository import ancestors
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor, now
from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    OrganizationRegistrationRequest,
)
from app.modules.organizations.services.registration import review_scope
from app.modules.permissions.catalog import effective_permissions
from app.modules.permissions.models import Permission
from app.modules.permissions.repositories import permission_users
from app.modules.portfolio_records.models import PortfolioRecord
from app.modules.portfolio_records.repositories import access_scope as record_scope
from app.modules.portfolio_records.repositories import coordinator_subject
from app.modules.public_coordinators.models import (
    PublicCoordinatorProfile,
    PublicCoordinatorRevision,
)
from app.modules.reports.models import ProgrammeReport
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.testimonials.models import Testimonial
from app.modules.users.models import User, UserProfile, UserStatus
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
# One organisation-wide permission decides who reviews these.
REVIEW_PERMISSIONS = {
    "volunteer_application": "volunteers.applications_review",
    "event_submission": "events.approve",
    "certificate_request": "certificates.review_events",
    "event_change": "events.approve",
    "public_profile": "coordinators.assignments.manage",
    "testimonial": "testimonials.publish",
}
NOTIFY_ACTIONS = {
    "SUBMITTED",
    "RESUBMITTED",
    "APPROVED",
    "VERIFIED",
    "REVISION_REQUESTED",
    "REJECTED",
    "CANCELLED",
    "PUBLISHED",
    "PSEA_APPROVED",
    "PSEA_REVISION_REQUESTED",
    "PSEA_REJECTED",
}


def review_reference(event: WorkflowEvent) -> str:
    """The record its review page opens, when that is not the reviewed record."""
    return str(event.payload.get("reference") or event.payload["entity_id"])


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
    if psea_version is not None and isinstance(entity, CoordinatorApplication):
        if (
            entity.status != "APPROVED"
            or entity.psea_status != "PENDING"
            or entity.psea_version != psea_version
        ):
            return [], None, False
    elif isinstance(entity, Event):
        if entity.status != "PENDING_APPROVAL":
            return [], None, False
    elif isinstance(entity, EventCertificateRequest):
        if entity.decision != "PENDING":
            return [], None, False
    elif isinstance(entity, EventApprovalRequest):
        # Changes can only be approved while the event is still ahead.
        if entity.status != "PENDING" or not await db.scalar(
            select(Event.id).where(
                Event.id == entity.event_id,
                Event.status == "OPEN",
                Event.start_at > now(),
            )
        ):
            return [], None, False
    elif isinstance(entity, EventReport):
        if entity.status != "SUBMITTED":
            return [], None, False
    elif isinstance(entity, PublicCoordinatorProfile):
        if not await db.scalar(
            select(PublicCoordinatorRevision.id).where(
                PublicCoordinatorRevision.id == entity.draft_revision_id,
                PublicCoordinatorRevision.status == "PENDING",
            )
        ):
            return [], None, False
    elif isinstance(entity, Testimonial):
        if entity.status != "PENDING" or entity.deleted_at is not None:
            return [], None, False
    elif isinstance(entity, ProgrammeReport):
        if entity.status != "WITH_DZONGKHAG":
            return [], None, False
    elif entity is None or entity.status != "PENDING":
        return [], None, False
    if isinstance(entity, (OrganizationRegistrationRequest, CoordinatorApplication)):
        owner = entity.applicant_user_id
    elif isinstance(entity, VolunteerConsent):
        owner = entity.volunteer_user_id
    elif isinstance(entity, Event):
        owner = entity.created_by_user_id
    elif isinstance(entity, EventCertificateRequest):
        owner = entity.requested_by_user_id
    elif isinstance(entity, (EventApprovalRequest, EventReport, ProgrammeReport)):
        owner = entity.submitted_by_user_id
    elif isinstance(entity, Testimonial):
        # Staff add stories for people without an account.
        owner = entity.submitter_user_id or entity.created_by_user_id
    else:
        owner = entity.user_id
    if not await db.scalar(select(undeleted_user_exists(owner))):
        return [], None, False
    candidates: ColumnElement[bool]
    if entity_type == "portfolio_record":
        record = cast(PortfolioRecord, entity)
        candidates = User.id.in_(permission_users("portfolio_records.review_all"))
        if record.review_destination != "ADMIN" and not await db.scalar(
            select(coordinator_subject(record.user_id))
        ):
            primary = (
                await db.execute(
                    select(Organization.id, Organization.location_id)
                    .join(
                        OrganizationMembership,
                        OrganizationMembership.organization_id == Organization.id,
                    )
                    .where(
                        OrganizationMembership.user_id == record.user_id,
                        OrganizationMembership.status == "ACTIVE",
                        OrganizationMembership.is_primary.is_(True),
                        Organization.status == "ACTIVE",
                    )
                )
            ).first()
            eligible = select(User.id).where(
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
                User.id != record.user_id,
                User.id.in_(permission_users("portfolio_records.review_scoped")),
                User.id.in_(permission_users("portfolio_records.read_scoped"))
                | User.id.in_(permission_users("portfolio_records.read_all")),
            )
            cluster = (
                eligible.where(
                    User.id.in_(
                        select(OCA.user_id).where(
                            OCA.organization_id == primary[0], live_assignment(OCA)
                        )
                    ),
                    role_exists(User.id, "CLUSTER_COORDINATOR"),
                )
                if primary and record.review_destination != "AREA_COORDINATOR"
                else eligible.where(false())
            )
            if await db.scalar(select(cluster.exists())):
                candidates = User.id.in_(cluster)
            else:
                location = (
                    primary[1]
                    if primary and primary[1] is not None
                    else await db.scalar(
                        select(UserProfile.location_id).where(
                            UserProfile.user_id == record.user_id
                        )
                    )
                )
                lineage = (
                    [node.id for node in await ancestors(db, location)]
                    if location
                    else []
                )
                area = eligible.where(
                    User.id.in_(
                        select(ACA.user_id).where(
                            ACA.administrative_area_id.in_(lineage),
                            live_assignment(ACA),
                        )
                    ),
                    role_exists(User.id, "DZONGKHAG_COORDINATOR"),
                )
                if record.review_destination == "ORGANIZATION_COORDINATOR":
                    area = area.where(false())
                if await db.scalar(select(area.exists())):
                    candidates = User.id.in_(area)
        candidates = candidates & (User.id != record.user_id)
    elif entity_type in {"volunteer_consent", "organization_membership"}:
        membership = entity_type == "organization_membership"
        review_entity = cast(OrganizationMembership | VolunteerConsent, entity)
        review_permission = (
            "organizations.memberships.review"
            if membership
            else "volunteers.consents.verify"
        )
        read_permission = (
            "organizations.memberships.read_scoped"
            if membership
            else "volunteers.consents.read_scoped"
        )
        can_read: ColumnElement[bool] = User.id.in_(permission_users(read_permission))
        if not membership:
            can_read = can_read | User.id.in_(
                permission_users("volunteers.consents.read_all")
            )
        cluster_ids = (
            select(User.id)
            .join(OCA, OCA.user_id == User.id)
            .where(
                OCA.organization_id == review_entity.organization_id,
                live_assignment(OCA),
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
                User.id != owner,
                role_exists(User.id, "CLUSTER_COORDINATOR"),
                User.id.in_(permission_users(review_permission)),
                can_read,
            )
        )
        if not membership:
            cluster_ids = cluster_ids.where(
                select(OrganizationMembership.id)
                .where(
                    OrganizationMembership.user_id == owner,
                    OrganizationMembership.organization_id
                    == review_entity.organization_id,
                    OrganizationMembership.is_primary.is_(True),
                    OrganizationMembership.status.in_(
                        ["PENDING", "REVISION_REQUIRED", "ACTIVE"]
                    ),
                )
                .exists()
            )
        has_cluster = settings.onboarding_review_destination == "COORDINATOR" and bool(
            await db.scalar(select(cluster_ids.exists()))
        )
        candidates = (
            User.id.in_(cluster_ids)
            if has_cluster
            else User.id.in_(
                permission_users(
                    "organizations.memberships.manage"
                    if membership
                    else "volunteers.consents.admin_override"
                )
            )
        )
        if (
            not membership
            and not has_cluster
            and settings.onboarding_consent_fallback == "ADMIN_AND_AREA"
        ):
            candidates = candidates | User.id.in_(
                select(ACA.user_id).where(live_assignment(ACA))
            )
        if owner:
            candidates = candidates & (User.id != owner)
    elif entity_type == "event_report":
        from app.modules.events.services.report_reviewers import report_reviewers

        reviewer_ids, _ = await report_reviewers(db, cast(EventReport, entity))
        candidates = User.id.in_(reviewer_ids)
    elif entity_type == "programme_report":
        from app.modules.reports.programme_recipients import forwarders

        reviewer_ids, _ = await forwarders(db, cast(ProgrammeReport, entity))
        candidates = User.id.in_(reviewer_ids)
    elif entity_type in REVIEW_PERMISSIONS:
        candidates = User.id.in_(permission_users(REVIEW_PERMISSIONS[entity_type])) & (
            User.id != owner
        )
        if submitted_by := event.payload.get("submitted_by"):
            # A reviewer may submit for someone else, and already knows about it.
            candidates = candidates & (User.id != uuid.UUID(submitted_by))
    elif entity_type == "organization_request":
        candidates = or_(
            User.id.in_(permission_users("organizations.requests.review")),
            User.id.in_(select(ACA.user_id).where(live_assignment(ACA)))
            if settings.onboarding_area_can_review_organizations
            else false(),
        ) & (User.id != owner)
    else:
        candidates = User.id.in_(
            permission_users("coordinators.applications.approve")
        ) & (User.id != owner)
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
        if entity_type in {"event_report", "programme_report"}:
            result.append(user)
            continue
        if entity_type in REVIEW_PERMISSIONS:
            from app.modules.permissions.repositories import get_user_permission_codes

            if REVIEW_PERMISSIONS[entity_type] in await get_user_permission_codes(
                db, uid
            ):
                result.append(user)
            continue
        if psea_version is not None:
            from app.modules.permissions.repositories import get_user_permission_codes

            if uid == owner or not {
                "coordinators.applications.read_all",
                "coordinators.applications.approve",
            }.issubset(await get_user_permission_codes(db, uid)):
                continue
        actor = WorkflowActor(
            uid,
            frozenset(effective_permissions(permissions[uid])),
            frozenset(roles[uid]),
            user.email_verified_at is not None,
        )
        if entity_type == "portfolio_record":
            if not {
                "portfolio_records.read_all",
                "portfolio_records.read_scoped",
            }.intersection(actor.permissions):
                continue
            try:
                if not await db.scalar(
                    select(PortfolioRecord.id).where(
                        PortfolioRecord.id == identifier,
                        record_scope(actor),
                    )
                ):
                    continue
                if not await db.scalar(
                    select(PortfolioRecord.id).where(
                        PortfolioRecord.id == identifier,
                        record_scope(actor, review=True),
                    )
                ):
                    continue
            except HTTPException:
                continue
        elif entity_type == "volunteer_consent":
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
        elif entity_type == "organization_membership":
            if not {
                "organizations.memberships.read_scoped",
                "organizations.memberships.review",
            }.issubset(actor.permissions):
                continue
            if not await db.scalar(
                select(OrganizationMembership.id).where(
                    OrganizationMembership.id == identifier,
                    membership_scope(actor, settings),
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
