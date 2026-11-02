"""Area coordinator dashboard access requires a live approval assignment."""

from fastapi import HTTPException
from sqlalchemy import select, text

from app.modules.permissions.models import Permission
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.roles.models import RolePermission
from app.modules.users.models import UserProfile

PRIVILEGED_USER_PERMISSIONS = {
    "users.manage_all",
    "users.create",
    "roles.assign",
    "permissions.update",
    "coordinators.applications.approve",
    "organizations.requests.approve",
    "organizations.memberships.review",
    "events.create",
    "events.approve",
}


async def area_ids(db, actor):
    if "users.manage_all" in await get_user_permission_codes(db, actor.id):
        return None
    rows = await db.scalars(
        text("""WITH RECURSIVE scope AS (
        SELECT l.id FROM administrative_area_coordinator_assignments a JOIN locations l ON l.id=a.administrative_area_id
        JOIN countries c ON c.id=l.country_id JOIN location_types t ON t.id=l.location_type_id
        WHERE a.user_id=:user AND a.is_active AND a.started_at<=clock_timestamp() AND a.ended_at IS NULL
        AND l.is_active AND c.is_active AND t.is_active
        UNION SELECT l.id FROM locations l JOIN scope s ON l.parent_id=s.id JOIN location_types t ON t.id=l.location_type_id
        WHERE l.is_active AND t.is_active
    ) SELECT id FROM scope"""),
        {"user": actor.id},
    )
    ids = list(rows)
    if not ids:
        raise HTTPException(403, "A live administrative-area assignment is required")
    return ids


async def allowed_user_ids(db, actor):
    ids = await area_ids(db, actor)
    if ids is None:
        return None
    return list(
        await db.scalars(
            select(UserProfile.user_id).where(UserProfile.location_id.in_(ids))
        )
    )


async def require_target(db, actor, user_id):
    ids = await allowed_user_ids(db, actor)
    if ids is not None and user_id not in ids:
        raise HTTPException(404, "User not found")
    if ids is not None and "users.manage_all" in await get_user_permission_codes(
        db, user_id
    ):
        raise HTTPException(403, "Coordinators cannot manage administrator accounts")


async def require_write(db, actor, role, location_id, target=None):
    ids = await area_ids(db, actor)
    if ids is None:
        return
    if target:
        await require_target(db, actor, target)
    if location_id not in ids:
        raise HTTPException(403, "Selected location is outside your assigned area")
    if role is not None:
        permissions = set(
            await db.scalars(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(RolePermission.role_id == role.id)
            )
        )
    elif target is not None:
        permissions = await get_user_permission_codes(db, target)
    else:
        permissions = set()
    if permissions & PRIVILEGED_USER_PERMISSIONS:
        raise HTTPException(
            403,
            "Coordinator appointments and privileged role assignments require an administrator",
        )
