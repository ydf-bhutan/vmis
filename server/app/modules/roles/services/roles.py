import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.permissions.catalog import PERMISSION_GROUPS, exceeds
from app.modules.permissions.models import Permission
from app.modules.permissions.repositories.permissions import (
    get_user_permission_codes,
    user_has_active_role,
)
from app.modules.roles.defaults import (
    ADMIN_REQUIRED_PERMISSIONS,
    LEGACY_ROLE_CODES,
)
from app.modules.roles.models import Role, RolePermission
from app.modules.roles.repositories.role_catalog import list_roles
from app.modules.roles.repositories.roles import (
    count_role_users,
    find_role_duplicate,
    get_permissions_by_ids,
    role_has_users,
)
from app.modules.roles.repositories.roles import (
    get_role as find_role,
)
from app.modules.roles.schemas import (
    RoleCreate,
    RolePermissionsUpdate,
    RoleRead,
    RoleUpdate,
)
from app.modules.users.models import User
from app.shared import PaginationMeta, PaginationParams

ROLE_MANAGEMENT = "access.administer"


def duplicate_role_detail(role: Role, code: str, name: str) -> str:
    conflicts: list[str] = []
    if role.code.lower() == code.lower():
        conflicts.append("code")
    if role.name.lower() == name.lower():
        conflicts.append("name")
    if len(conflicts) == 1:
        return f"Role {conflicts[0]} already exists"
    return "Role code and name already exist"


async def get_roles(
    session: AsyncSession, pagination: PaginationParams
) -> tuple[list[RoleRead], PaginationMeta]:
    roles, meta = await list_roles(session, pagination)
    counts = await count_role_users(session, [role.id for role in roles])
    return [role_read(role, counts.get(role.id, 0)) for role in roles], meta


async def get_role(session: AsyncSession, role_id: uuid.UUID) -> RoleRead:
    role = await find_role(session, role_id)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    counts = await count_role_users(session, [role.id])
    return role_read(role, counts.get(role.id, 0))


def required_permissions(role: Role) -> set[str]:
    """Permissions this role holds and must keep; granting others stays optional."""
    if role.code != "ADMIN":
        return set()
    return {
        grant.permission.code for grant in role.permissions
    } & ADMIN_REQUIRED_PERMISSIONS


def role_read(role: Role, assigned_user_count: int = 0) -> RoleRead:
    return RoleRead(
        id=role.id,
        code=role.code,
        name=role.name,
        description=role.description,
        is_system_role=role.is_system_role,
        is_active=role.is_active,
        assigned_user_count=assigned_user_count,
        permissions=sorted(
            item.permission.code
            for item in role.permissions
            if item.permission.code in PERMISSION_GROUPS
            and item.permission.is_active is not False
        ),
        required_permissions=sorted(required_permissions(role)),
    )


async def _validated_permissions(
    session: AsyncSession, ids: list[uuid.UUID]
) -> list[Permission]:
    permissions = await get_permissions_by_ids(session, ids)
    if len(permissions) != len(ids):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Invalid permission ID"
        )
    return permissions


async def _require_delegation(
    session: AsyncSession,
    actor: User | None,
    role: Role | None = None,
    permissions: list[Permission] | None = None,
) -> None:
    if actor is None:
        return
    actor_permissions = await get_user_permission_codes(session, actor.id)
    if ROLE_MANAGEMENT not in actor_permissions:
        raise HTTPException(403, "Manage roles and permissions access is required")
    if await user_has_active_role(session, actor.id, "ADMIN"):
        return
    codes = {permission.code for permission in permissions or ()}
    if role is not None:
        if role.code == "ADMIN":
            raise HTTPException(
                403, "Only an administrator can manage administrator permissions"
            )
        codes.update(grant.permission.code for grant in role.permissions)
    if exceeds(codes, actor_permissions):
        raise HTTPException(
            403, "You can manage only roles and permissions within your own access"
        )


async def create_role(
    session: AsyncSession, data: RoleCreate, *, actor: User | None = None
) -> RoleRead:
    if data.code in LEGACY_ROLE_CODES:
        raise HTTPException(status.HTTP_409_CONFLICT, "This role code is reserved")
    duplicate = await find_role_duplicate(session, data.code, data.name)
    if duplicate is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            duplicate_role_detail(duplicate, data.code, data.name),
        )
    permissions = await _validated_permissions(session, data.permission_ids)
    await _require_delegation(session, actor, permissions=permissions)
    role = Role(
        code=data.code,
        name=data.name,
        description=data.description,
        is_system_role=False,
        is_active=True,
    )
    role.permissions = [
        RolePermission(permission_id=permission.id, permission=permission)
        for permission in permissions
    ]
    session.add(role)
    try:
        if actor is not None:
            await session.flush()
            await capture(
                session,
                actor_user_id=actor.id,
                action="ROLE_CREATED",
                entity_type="role",
                entity_id=role.id,
                changes={
                    "after": {
                        "name": role.name,
                        "code": role.code,
                        "permissions": sorted(
                            permission.code for permission in permissions
                        ),
                    }
                },
            )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Role code or name already exists"
        ) from exc
    return role_read(role, 0)


async def update_role(
    session: AsyncSession,
    role_id: uuid.UUID,
    data: RoleUpdate,
    *,
    actor: User | None = None,
) -> RoleRead:
    role = await find_role(session, role_id, for_update=True)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    if role.is_system_role:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Only the permissions of a system role can be edited",
        )
    duplicate = await find_role_duplicate(
        session, role.code, data.name, exclude_id=role.id
    )
    if duplicate is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            duplicate_role_detail(duplicate, role.code, data.name),
        )
    permissions = await _validated_permissions(session, data.permission_ids)
    await _require_delegation(session, actor, role, permissions)
    previous = {
        "name": role.name,
        "permissions": sorted(grant.permission.code for grant in role.permissions),
    }
    current = {
        "name": data.name,
        "permissions": sorted(permission.code for permission in permissions),
    }
    changed_fields = [key for key in previous if previous[key] != current[key]]
    if role.description != data.description:
        changed_fields.append("description")
    role.name = data.name
    role.description = data.description
    permission_by_id = {item.permission_id: item for item in role.permissions}
    selected = {permission.id for permission in permissions}
    role.permissions = [
        permission_by_id.get(permission.id)
        or RolePermission(permission_id=permission.id, permission=permission)
        for permission in permissions
    ]
    assert {item.permission_id for item in role.permissions} == selected
    try:
        if actor is not None and changed_fields:
            await capture(
                session,
                actor_user_id=actor.id,
                action="ROLE_UPDATED",
                entity_type="role",
                entity_id=role.id,
                target={"name": role.name},
                changes={
                    "changed_fields": sorted(changed_fields),
                    "before": previous,
                    "after": current,
                    "added": sorted(
                        set(current["permissions"]) - set(previous["permissions"])
                    ),
                    "removed": sorted(
                        set(previous["permissions"]) - set(current["permissions"])
                    ),
                },
            )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Role name already exists"
        ) from exc
    counts = await count_role_users(session, [role.id])
    return role_read(role, counts.get(role.id, 0))


async def set_role_status(
    session: AsyncSession,
    role_id: uuid.UUID,
    is_active: bool,
    *,
    actor: User | None = None,
) -> RoleRead:
    role = await find_role(session, role_id, for_update=True)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    if role.is_system_role:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "System roles cannot change status"
        )
    await _require_delegation(session, actor, role)
    previous = role.is_active
    role.is_active = is_active
    if actor is not None and previous != is_active:
        await capture(
            session,
            actor_user_id=actor.id,
            action="ROLE_STATUS_UPDATED",
            entity_type="role",
            entity_id=role.id,
            changes={
                "before": {"is_active": previous},
                "after": {"is_active": is_active},
            },
        )
    await session.commit()
    counts = await count_role_users(session, [role.id])
    return role_read(role, counts.get(role.id, 0))


async def update_role_permissions(
    session: AsyncSession,
    role_id: uuid.UUID,
    data: RolePermissionsUpdate,
    *,
    actor: User | None = None,
) -> RoleRead:
    role = await find_role(session, role_id, for_update=True)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    permissions = await _validated_permissions(session, data.permission_ids)
    await _require_delegation(session, actor, role, permissions)
    previous_codes = {grant.permission.code for grant in role.permissions}
    next_codes = {permission.code for permission in permissions}
    if lost := required_permissions(role) - next_codes:
        names = ", ".join(
            f'"{group.name}"'
            for code, group in PERMISSION_GROUPS.items()
            if code in lost
        )
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"The Administrator role must keep {names}, so that administrators "
            "can always manage VMIS.",
        )
    if actor is not None and previous_codes != next_codes:
        await capture(
            session,
            actor_user_id=actor.id,
            action="ROLE_PERMISSIONS_UPDATED",
            entity_type="role",
            entity_id=role.id,
            changes={
                "added": sorted(next_codes - previous_codes),
                "removed": sorted(previous_codes - next_codes),
            },
        )
    existing = {item.permission_id: item for item in role.permissions}
    role.permissions = [
        existing.get(permission.id)
        or RolePermission(permission_id=permission.id, permission=permission)
        for permission in permissions
    ]
    await session.commit()
    counts = await count_role_users(session, [role.id])
    return role_read(role, counts.get(role.id, 0))


async def delete_role(
    session: AsyncSession, role_id: uuid.UUID, *, actor: User | None = None
) -> None:
    role = await find_role(session, role_id, for_update=True)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    if role.is_system_role:
        raise HTTPException(status.HTTP_409_CONFLICT, "System roles cannot be deleted")
    await _require_delegation(session, actor, role)
    if await role_has_users(session, role.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This role cannot be deleted because it is currently assigned to one "
            "or more users. Reassign those users to another role before deleting "
            "this role.",
        )
    if actor is not None:
        await capture(
            session,
            actor_user_id=actor.id,
            action="ROLE_DELETED",
            entity_type="role",
            entity_id=role.id,
            changes={
                "before": {
                    "name": role.name,
                    "code": role.code,
                    "permissions": sorted(
                        grant.permission.code for grant in role.permissions
                    ),
                },
                "after": None,
            },
        )
    await session.delete(role)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This role is still referenced by an account or a content audience.",
        ) from exc
