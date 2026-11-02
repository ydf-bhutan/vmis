"""Own-account view; never accepts a user ID from a client."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.models import Country, LocationType
from app.modules.locations.repositories.location_repository import ancestors
from app.modules.onboarding.services.common import WorkflowActor, now
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserProfile
from app.modules.users.schemas.account import (
    AccountCountry,
    AccountLocation,
    AccountMembership,
    AccountSettingsRead,
)
from app.modules.users.schemas.management import UserRoleRead
from app.modules.users.services.identity import current_identity
from app.modules.volunteers.models import VolunteerProfile
from app.modules.volunteers.schemas import (
    PersonalProfileResponse,
    VolunteerProfileResponse,
)


async def settings_view(
    db: AsyncSession, user: User, actor: WorkflowActor
) -> AccountSettingsRead:
    identity_profile = await db.get(UserProfile, user.id)
    profile = identity_profile if "profile.read" in actor.permissions else None
    roles = (
        (
            await db.execute(
                select(Role.id, Role.code, Role.name)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(
                    UserRole.user_id == user.id,
                    Role.is_active.is_(True),
                    (UserRole.expires_at.is_(None)) | (UserRole.expires_at > now()),
                )
                .order_by(Role.name)
            )
        )
        .mappings()
        .all()
    )
    volunteer = (
        await db.scalar(
            select(VolunteerProfile).where(VolunteerProfile.user_id == user.id)
        )
        if profile and "volunteers.profile.read_own" in actor.permissions
        else None
    )
    country = (
        await db.get(Country, profile.country_id)
        if profile and profile.country_id
        else None
    )
    path = []
    if profile and profile.location_id:
        nodes = await ancestors(db, profile.location_id)
        types = {
            row.id: row
            for row in (
                await db.scalars(
                    select(LocationType).where(
                        LocationType.id.in_({node.location_type_id for node in nodes})
                    )
                )
            ).all()
        }
        path = [
            {
                "id": node.id,
                "name": node.name,
                "type_code": types[node.location_type_id].code,
                "type_name": types[node.location_type_id].name,
            }
            for node in nodes
        ]
        if country is None and nodes:
            country = await db.get(Country, nodes[0].country_id)
    membership = None
    if profile:
        membership = (
            (
                await db.execute(
                    select(
                        OrganizationMembership.organization_id,
                        Organization.name.label("organization_name"),
                        OrganizationMembership.status,
                    )
                    .join(
                        Organization,
                        Organization.id == OrganizationMembership.organization_id,
                    )
                    .where(
                        OrganizationMembership.user_id == user.id,
                        OrganizationMembership.is_primary.is_(True),
                        OrganizationMembership.status.in_(["ACTIVE", "PENDING"]),
                    )
                    .order_by(
                        (OrganizationMembership.status == "ACTIVE").desc(),
                        OrganizationMembership.created_at.desc(),
                        OrganizationMembership.id,
                    )
                    .limit(1)
                )
            )
            .mappings()
            .first()
        )
    return AccountSettingsRead(
        account=current_identity(user, identity_profile, set(actor.permissions)),
        roles=[UserRoleRead.model_validate(role) for role in roles],
        profile=PersonalProfileResponse.model_validate(profile) if profile else None,
        volunteer_profile=VolunteerProfileResponse.model_validate(volunteer)
        if volunteer
        else None,
        country=AccountCountry.model_validate(country) if country else None,
        location_path=[AccountLocation.model_validate(node) for node in path],
        membership=AccountMembership.model_validate(membership) if membership else None,
        email_verified_at=user.email_verified_at,
        last_login_at=user.last_login_at,
        password_changed_at=user.password_changed_at,
        created_at=user.created_at,
    )
