import uuid

from fastapi import HTTPException
from sqlalchemy import SQLColumnExpression, exists, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.config import Settings
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.repositories.eligibility import (
    assignment_has_clearance,
    assignment_in_term,
    effective_role_code,
)
from app.modules.locations.models import Country, Location, LocationType
from app.modules.onboarding.services.common import WorkflowActor, now
from app.modules.organizations.models import Organization
from app.modules.organizations.models import OrganizationMembership as Membership
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.volunteers.models import VolunteerConsent


def role_exists(
    user_id: uuid.UUID | SQLColumnExpression[uuid.UUID],
    code: str,
    *,
    read_only: bool = False,
):
    account = aliased(User)
    return exists(
        select(UserRole.user_id)
        .join(Role, Role.id == UserRole.role_id)
        .join(account, account.id == UserRole.user_id)
        .where(
            UserRole.user_id == user_id,
            (
                Role.code
                if read_only
                else effective_role_code(
                    Role.code, UserRole.user_id, now(), correlate=(UserRole,)
                )
            )
            == code,
            Role.is_active.is_(True),
            account.status == UserStatus.ACTIVE,
            (UserRole.expires_at.is_(None)) | (UserRole.expires_at > now()),
        )
    )


def live_assignment(model, *, read_only: bool = False):
    return assignment_in_term(model, now()) & assignment_has_clearance(
        model, require_certificate=not read_only
    )


def organization_scope(user_id: uuid.UUID, *, read_only: bool = False):
    return (
        select(OCA.organization_id)
        .join(Organization, Organization.id == OCA.organization_id)
        .where(
            OCA.user_id == user_id,
            live_assignment(OCA, read_only=read_only),
            Organization.status == "ACTIVE",
            role_exists(user_id, "CLUSTER_COORDINATOR", read_only=read_only),
        )
    )


def area_scope(user_id: uuid.UUID, *, read_only: bool = False):
    return select(ACA.administrative_area_id).where(
        ACA.user_id == user_id,
        live_assignment(ACA, read_only=read_only),
        role_exists(user_id, "DZONGKHAG_COORDINATOR", read_only=read_only),
    )


def area_descendants(user_id: uuid.UUID, *, read_only: bool = False):
    tree = (
        select(Location.id, literal(0).label("depth"))
        .where(
            Location.id.in_(area_scope(user_id, read_only=read_only)),
            Location.is_active.is_(True),
        )
        .cte(recursive=True)
    )
    tree = tree.union_all(
        select(Location.id, tree.c.depth + 1)
        .join(tree, Location.parent_id == tree.c.id)
        .where(Location.is_active.is_(True), tree.c.depth < 63)
    )
    return select(tree.c.id)


def volunteer_scope(actor: WorkflowActor, *, read_only: bool = False):
    """Scope personal profiles through current affiliations and live assignments."""
    if "volunteers.read_all" in actor.permissions:
        return literal(True)
    areas = area_descendants(actor.user_id, read_only=read_only)
    affiliation = exists(
        select(Membership.id).where(
            Membership.user_id == User.id,
            Membership.status == "ACTIVE",
            Membership.organization_id.in_(
                organization_scope(actor.user_id, read_only=read_only)
            ),
        )
    )
    area_affiliation = exists(
        select(Membership.id)
        .join(Organization, Organization.id == Membership.organization_id)
        .where(
            Membership.user_id == User.id,
            Membership.status == "ACTIVE",
            Organization.status == "ACTIVE",
            Organization.location_id.in_(areas),
        )
    )
    personal_area = exists(
        select(UserProfile.user_id)
        .where(
            UserProfile.user_id == User.id,
            UserProfile.location_id.in_(areas),
        )
        .correlate(User)
    )
    return affiliation | area_affiliation | personal_area


def authorized_volunteers(actor: WorkflowActor, *, read_only: bool = False):
    actor.require(
        "volunteers.read_all"
        if "volunteers.read_all" in actor.permissions
        else "volunteers.read_scoped"
    )
    return select(User).where(
        User.deleted_at.is_(None),
        User.volunteer_enrolled_at.is_not(None),
        volunteer_scope(actor, read_only=read_only),
    )


def cluster_eligible_for_organization(organization_id):
    return exists(
        select(OCA.id).where(
            OCA.organization_id == organization_id,
            live_assignment(OCA),
            role_exists(OCA.user_id, "CLUSTER_COORDINATOR"),
        )
    )


def consent_scope(actor: WorkflowActor, settings: Settings, *, review: bool = False):
    if "volunteers.consents.admin_override" in actor.permissions or (
        not review and "volunteers.consents.read_all" in actor.permissions
    ):
        return literal(True)
    if settings.onboarding_review_destination == "ADMIN":
        return literal(False)
    primary = exists(
        select(Membership.id).where(
            Membership.user_id == VolunteerConsent.volunteer_user_id,
            Membership.organization_id == VolunteerConsent.organization_id,
            Membership.status.in_(["ACTIVE", "PENDING", "REVISION_REQUIRED"]),
            Membership.is_primary.is_(True),
        )
    )
    allowed = primary & VolunteerConsent.organization_id.in_(
        organization_scope(actor.user_id, read_only=not review)
    )
    if settings.onboarding_consent_fallback == "ADMIN_AND_AREA":
        org_location = (
            select(Organization.location_id)
            .where(Organization.id == VolunteerConsent.organization_id)
            .scalar_subquery()
        )
        own_location = (
            select(UserProfile.location_id)
            .where(UserProfile.user_id == VolunteerConsent.volunteer_user_id)
            .scalar_subquery()
        )
        from sqlalchemy import func

        area_allowed = func.coalesce(org_location, own_location).in_(
            area_descendants(actor.user_id, read_only=not review)
        )
        allowed = allowed | (
            (~cluster_eligible_for_organization(VolunteerConsent.organization_id))
            & area_allowed
        )
    return allowed


def managed_organization_scope(user_id: uuid.UUID, *, read_only: bool = False):
    return (Organization.status == "ACTIVE") & or_(
        Organization.id.in_(organization_scope(user_id, read_only=read_only)),
        Organization.location_id.in_(area_descendants(user_id, read_only=read_only)),
    )


async def require_managed_organization(
    db: AsyncSession,
    actor: WorkflowActor,
    organization_id: uuid.UUID,
    *,
    write: bool = False,
):
    global_permission = "organizations.update" if write else "organizations.read"
    scoped_permission = (
        "organizations.update_scoped" if write else "organizations.read_scoped"
    )
    if global_permission in actor.permissions:
        return
    actor.require(scoped_permission)
    if (
        await db.scalar(
            select(Organization.id).where(
                Organization.id == organization_id,
                managed_organization_scope(actor.user_id, read_only=not write),
            )
        )
        is None
    ):
        raise HTTPException(404, "Organization / Institution not found")


def managed_membership_scope(actor: WorkflowActor, *, read_only: bool = False):
    if "organizations.memberships.manage" in actor.permissions:
        return literal(True)
    return Membership.organization_id.in_(
        select(Organization.id).where(
            managed_organization_scope(actor.user_id, read_only=read_only)
        )
    )


def membership_scope(
    actor: WorkflowActor, settings: Settings, *, read_only: bool = False
):
    if "organizations.memberships.manage" in actor.permissions:
        return literal(True)
    if settings.onboarding_review_destination == "ADMIN":
        return literal(False)
    return or_(
        Membership.organization_id.in_(
            organization_scope(actor.user_id, read_only=read_only)
        ),
        Membership.organization_id.in_(
            select(Organization.id).where(
                Organization.status == "ACTIVE",
                Organization.location_id.in_(
                    area_descendants(actor.user_id, read_only=read_only)
                ),
            )
        ),
    )


async def require_consent_scope(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    consent_id: uuid.UUID,
    permission: str,
) -> None:
    actor.require(permission)
    if (
        await db.scalar(
            select(VolunteerConsent.id).where(
                VolunteerConsent.id == consent_id,
                consent_scope(
                    actor,
                    settings,
                    review=permission
                    in {
                        "volunteers.consents.verify",
                        "volunteers.consents.reject",
                        "volunteers.consents.request_revision",
                    },
                ),
            )
        )
        is None
    ):
        raise HTTPException(
            403, "Consent is outside the coordinator's authorized scope"
        )


async def validate_area(db: AsyncSession, area_id: uuid.UUID) -> Location:
    row = await db.scalar(
        select(Location)
        .join(LocationType, LocationType.id == Location.location_type_id)
        .join(Country, Country.id == Location.country_id)
        .where(
            Location.id == area_id,
            Location.is_active.is_(True),
            LocationType.is_active.is_(True),
            Country.is_active.is_(True),
            Country.is_bhutan.is_(True),
            LocationType.code == "DZONGKHAG",
        )
        .with_for_update(of=Location)
    )
    if row is None:
        raise HTTPException(
            422, "Administrative-area target must be an active Bhutan Dzongkhag"
        )
    return row


async def require_organization_scope(
    db: AsyncSession,
    actor: WorkflowActor,
    organization_id: uuid.UUID,
    permission: str,
    settings: Settings | None = None,
) -> None:
    actor.require(permission)
    if "organizations.memberships.manage" in actor.permissions:
        return
    if settings is not None and settings.onboarding_review_destination == "ADMIN":
        raise HTTPException(
            403, "Membership requests are currently reviewed by administrators"
        )
    if (
        await db.scalar(
            select(Organization.id).where(
                Organization.id == organization_id,
                or_(
                    Organization.id.in_(organization_scope(actor.user_id)),
                    (Organization.status == "ACTIVE")
                    & Organization.location_id.in_(area_descendants(actor.user_id)),
                ),
            )
        )
        is None
    ):
        raise HTTPException(
            403, "Organization is outside the coordinator's authorized scope"
        )
