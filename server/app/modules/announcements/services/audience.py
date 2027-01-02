"""The audience an account belongs to when reading announcements."""

from datetime import UTC, datetime

from sqlalchemy import select

from app.modules.coordinators.services.scope import area_scope, organization_scope
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService
from app.modules.locations.repositories.location_repository import hierarchy_cte
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.roles.repositories.roles import audience_role_ids
from app.modules.users.models import UserProfile


async def actor_scope(files: FileService, actor: FileActor):
    db = files.db
    role_ids = await audience_role_ids(db, actor.user_id)
    organization_ids = set(
        (
            await db.scalars(
                select(OrganizationMembership.organization_id).where(
                    OrganizationMembership.user_id == actor.user_id,
                    OrganizationMembership.status == "ACTIVE",
                )
            )
        ).all()
    )
    organization_ids.update((await db.scalars(organization_scope(actor.user_id))).all())
    location_ids = set((await db.scalars(area_scope(actor.user_id))).all())
    profile_location = await db.scalar(
        select(UserProfile.location_id).where(UserProfile.user_id == actor.user_id)
    )
    location_seeds = set(location_ids)
    if profile_location:
        location_seeds.add(profile_location)
    if organization_ids:
        organization_locations = (
            await db.scalars(
                select(Organization.location_id).where(
                    Organization.id.in_(organization_ids),
                    Organization.location_id.is_not(None),
                )
            )
        ).all()
        location_seeds.update(
            value for value in organization_locations if value is not None
        )
    if location_seeds:
        ancestry = hierarchy_cte(location_seeds, ancestors=True, max_depth=11)
        location_ids.update(await db.scalars(select(ancestry.c.id).distinct()))
    return role_ids, location_ids, organization_ids


async def in_audience(files: FileService, actor: FileActor, row) -> bool:
    """Published to this account: what a reader sees, whatever else they manage."""
    if (
        row.status != "PUBLISHED"
        or not row.published_at
        or row.published_at > datetime.now(UTC)
    ):
        return False
    role_ids, location_ids, organization_ids = await actor_scope(files, actor)
    role_targets = {item.role_id for item in row.roles}
    location_targets = {item.location_id for item in row.locations}
    organization_targets = {item.organization_id for item in row.organizations}
    return row.target_all or (
        (not role_targets or bool(role_targets & role_ids))
        and (not location_targets or bool(location_targets & location_ids))
        and (not organization_targets or bool(organization_targets & organization_ids))
    )
