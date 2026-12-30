"""Coordinators manage only accounts inside their live assignment."""

from fastapi import HTTPException
from sqlalchemy import select, text

from app.modules.onboarding.services.common import active_roles
from app.modules.organizations.models import OrganizationMembership
from app.modules.users.models import UserProfile


async def held_roles(db, user_id):
    """Role codes, including a coordinator role still waiting for clearance.

    A person must not see more accounts while their clearance is incomplete.
    """
    from app.modules.coordinators.services.scope import role_exists

    return {
        code
        for code in ("ADMIN", "CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR")
        if await db.scalar(select(role_exists(user_id, code, read_only=True)))
    }


async def area_ids(db, actor):
    roles = await held_roles(db, actor.id)
    if "ADMIN" in roles or "DZONGKHAG_COORDINATOR" not in roles:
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


async def member_ids(db, actor):
    """Accounts in a Cluster Coordinator's Organizations / Institutions.

    None means the account is not limited this way. No assignment means no accounts.
    """
    from app.modules.coordinators.services.scope import organization_scope

    roles = await held_roles(db, actor.id)
    if "ADMIN" in roles or "CLUSTER_COORDINATOR" not in roles:
        return None
    return list(
        await db.scalars(
            select(OrganizationMembership.user_id)
            .where(
                OrganizationMembership.status == "ACTIVE",
                OrganizationMembership.organization_id.in_(
                    organization_scope(actor.id)
                ),
            )
            .distinct()
        )
    )


async def is_limited(db, actor):
    return (
        await area_ids(db, actor) is not None or await member_ids(db, actor) is not None
    )


async def allowed_user_ids(db, actor):
    ids = await area_ids(db, actor)
    if ids is None:
        return await member_ids(db, actor)
    return list(
        await db.scalars(
            select(UserProfile.user_id).where(UserProfile.location_id.in_(ids))
        )
    )


async def require_target(db, actor, user_id):
    ids = await allowed_user_ids(db, actor)
    if ids is not None and user_id not in ids:
        raise HTTPException(404, "User not found")
    if ids is not None and "ADMIN" in await active_roles(db, user_id):
        raise HTTPException(403, "Coordinators cannot manage administrator accounts")


async def require_write(db, actor, role, location_id, target=None):
    ids = await area_ids(db, actor)
    if ids is None and await member_ids(db, actor) is None:
        return
    if target:
        await require_target(db, actor, target)
    elif ids is None:
        raise HTTPException(403, "Only an administrator can add this account")
    if ids is not None and location_id not in ids:
        raise HTTPException(403, "Selected location is outside your assigned area")
    codes = {role.code} if role is not None else await active_roles(db, target)
    if not codes <= {"USER"}:
        raise HTTPException(
            403,
            "Coordinator appointments and privileged role assignments require an administrator",
        )
