from datetime import UTC, datetime

from fastapi import Response

from app.modules.announcements.services.audience import actor_scope
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService


def private(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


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


async def can_view(files: FileService, actor: FileActor, row) -> bool:
    return "announcements.read" in actor.permissions or await in_audience(
        files, actor, row
    )
