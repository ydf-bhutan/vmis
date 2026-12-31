"""Who might review a submission, as a query."""

import uuid
from typing import Any, cast

from sqlalchemy import false, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.core.config import Settings
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.services.scope import live_assignment, role_exists
from app.modules.events.models import (
    Event,
    EventApprovalRequest,
    EventCertificateRequest,
    EventReport,
)
from app.modules.locations.repositories.location_repository import ancestors
from app.modules.onboarding.models import WorkflowEvent
from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    OrganizationRegistrationRequest,
)
from app.modules.permissions.repositories import permission_users
from app.modules.portfolio_records.models import PortfolioRecord
from app.modules.portfolio_records.repositories.portfolio_records import (
    coordinator_subject,
)
from app.modules.reports.models import ProgrammeReport
from app.modules.testimonials.models import Testimonial
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.volunteers.models import VolunteerConsent

# One organisation-wide permission decides who reviews these.
REVIEW_PERMISSIONS = {
    "volunteer_application": "volunteers.applications_review",
    "event_submission": "events.approve",
    "certificate_request": "certificates.review_events",
    "event_change": "events.approve",
    "public_profile": "coordinators.assignments.manage",
    "testimonial": "testimonials.publish",
}


def submission_owner(
    entity: Any,
) -> uuid.UUID | None:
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
    return owner


async def portfolio_candidates(
    db: AsyncSession,
    entity: Any,
) -> ColumnElement[bool]:
    record = cast(PortfolioRecord, entity)
    candidates: ColumnElement[bool] = User.id.in_(
        permission_users("portfolio_records.review_all")
    )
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
                [node.id for node in await ancestors(db, location)] if location else []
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
    return candidates


async def affiliation_candidates(
    db: AsyncSession,
    settings: Settings,
    entity: Any,
    entity_type: str,
    owner: uuid.UUID | None,
) -> ColumnElement[bool]:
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
                OrganizationMembership.organization_id == review_entity.organization_id,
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
    candidates: ColumnElement[bool] = (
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
    return candidates


async def review_candidates(
    db: AsyncSession,
    event: WorkflowEvent,
    settings: Settings,
    entity: Any,
    entity_type: str,
    owner: uuid.UUID | None,
) -> ColumnElement[bool]:
    candidates: ColumnElement[bool]
    if entity_type == "portfolio_record":
        candidates = await portfolio_candidates(db, entity)
    elif entity_type in {"volunteer_consent", "organization_membership"}:
        candidates = await affiliation_candidates(
            db, settings, entity, entity_type, owner
        )
    elif entity_type == "event_report":
        from app.modules.events.services.report_reviewers import report_reviewers

        reviewer_ids, _ = await report_reviewers(db, cast(EventReport, entity))
        candidates = User.id.in_(reviewer_ids)
    elif entity_type == "programme_report":
        from app.modules.reports.services.programme_recipients import forwarders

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
    return candidates
