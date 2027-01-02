"""Who an announcement is for."""

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.announcements.models import (
    Announcement,
    AnnouncementLocation,
    AnnouncementOrganization,
    AnnouncementRole,
)
from app.modules.locations.models import Location, LocationType
from app.modules.organizations.models import Organization
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import audience_role_available


async def validate_audience(db: AsyncSession, data) -> None:
    if data.target_all:
        return
    if not (data.role_ids or data.location_ids or data.organization_ids):
        raise HTTPException(422, "Select at least one target audience")
    if data.role_ids:
        found = set(
            (
                await db.scalars(
                    select(Role.id).where(
                        Role.id.in_(data.role_ids),
                        audience_role_available(),
                    )
                )
            ).all()
        )
        if found != set(data.role_ids):
            raise HTTPException(422, "One or more selected role values are invalid")
    if data.location_ids:
        found = set(
            (
                await db.scalars(
                    select(Location.id)
                    .join(LocationType, LocationType.id == Location.location_type_id)
                    .where(
                        Location.id.in_(data.location_ids),
                        Location.is_active.is_(True),
                        LocationType.code == "DZONGKHAG",
                    )
                )
            ).all()
        )
        if found != set(data.location_ids):
            raise HTTPException(
                422, "One or more selected Dzongkhag values are invalid"
            )
    if data.organization_ids:
        found = set(
            (
                await db.scalars(
                    select(Organization.id).where(
                        Organization.id.in_(data.organization_ids),
                        Organization.status == "ACTIVE",
                    )
                )
            ).all()
        )
        if found != set(data.organization_ids):
            raise HTTPException(
                422, "One or more selected organization values are invalid"
            )


async def replace_audience(db: AsyncSession, row: Announcement, data) -> None:
    await validate_audience(db, data)
    row.target_all = data.target_all
    await db.execute(
        delete(AnnouncementRole).where(AnnouncementRole.announcement_id == row.id)
    )
    await db.execute(
        delete(AnnouncementLocation).where(
            AnnouncementLocation.announcement_id == row.id
        )
    )
    await db.execute(
        delete(AnnouncementOrganization).where(
            AnnouncementOrganization.announcement_id == row.id
        )
    )
    if not data.target_all:
        # Do not assign these through unloaded AsyncSession relationships. The
        # assignment first reads the old collection and can trigger implicit IO,
        # which SQLAlchemy correctly rejects with MissingGreenlet (xd2s).
        db.add_all(
            [
                AnnouncementRole(announcement_id=row.id, role_id=value)
                for value in data.role_ids
            ]
            + [
                AnnouncementLocation(announcement_id=row.id, location_id=value)
                for value in data.location_ids
            ]
            + [
                AnnouncementOrganization(announcement_id=row.id, organization_id=value)
                for value in data.organization_ids
            ]
        )
