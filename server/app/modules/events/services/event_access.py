import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event
from app.modules.events.repositories import access as access_repo


async def event_visibility_context(
    db: AsyncSession, actor_id: uuid.UUID
) -> tuple[bool, bool]:
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(db, actor_id)
    is_admin = "events.manage_all" in permissions
    return is_admin, "events.approve" in permissions


async def require_event_visible(
    db: AsyncSession,
    event: Event,
    actor_id: uuid.UUID,
    *,
    is_admin: bool,
    can_review: bool,
    read_only: bool = False,
) -> None:
    pending_change_request = any(
        request.request_type == "CHANGE" and request.status == "PENDING"
        for request in event.approval_requests
    )
    reviewer_visible = can_review and (
        event.status == "PENDING_APPROVAL" or pending_change_request
    )
    # Seeing every event does not extend to other people's drafts.
    if not (
        (is_admin and event.status != "DRAFT")
        or event.created_by_user_id == actor_id
        or reviewer_visible
        or await access_repo.co_managed_event_ids(
            db, actor_id, [event.id], read_only=read_only
        )
    ):
        raise HTTPException(404, "Event not found")


async def require_owner_or_admin(
    db: AsyncSession, event: Event, actor_id: uuid.UUID
) -> None:
    if event.created_by_user_id == actor_id:
        return
    from app.modules.permissions.repositories import get_user_permission_codes

    # Drafts stay private to their creator and co-managers, even for admins.
    if event.status == "DRAFT" or "events.manage_all" not in (
        await get_user_permission_codes(db, actor_id)
    ):
        raise HTTPException(404, "Event not found")


async def require_other_reviewer(
    db: AsyncSession, actor_id: uuid.UUID, submitter_ids: set[uuid.UUID]
) -> None:
    from app.modules.permissions.repositories import get_user_permission_codes

    # Whoever publishes directly has no approval to wait for in the first place.
    if actor_id in submitter_ids and "events.manage_all" not in (
        await get_user_permission_codes(db, actor_id)
    ):
        raise HTTPException(403, "Another reviewer must review your event")


async def require_event_management_access(
    db: AsyncSession, event: Event, actor_id: uuid.UUID
) -> None:
    if event.created_by_user_id != actor_id and await access_repo.co_managed_event_ids(
        db, actor_id, [event.id]
    ):
        return
    await require_owner_or_admin(db, event, actor_id)
