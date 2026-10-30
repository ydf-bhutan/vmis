import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.permissions.catalog import RETIRED_CODES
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
from app.shared import PaginationMeta, PaginationParams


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
            if item.permission.code not in RETIRED_CODES
            and item.permission.is_active is not False
        ),
    )


async def _validated_permissions(session: AsyncSession, ids: list[uuid.UUID]):
    permissions = await get_permissions_by_ids(session, ids)
    if len(permissions) != len(ids):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Invalid permission ID"
        )
    return permissions


async def create_role(session: AsyncSession, data: RoleCreate) -> RoleRead:
    duplicate = await find_role_duplicate(session, data.code, data.name)
    if duplicate is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            duplicate_role_detail(duplicate, data.code, data.name),
        )
    permissions = await _validated_permissions(session, data.permission_ids)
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
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Role code or name already exists"
        ) from exc
    return role_read(role, 0)


async def update_role(
    session: AsyncSession, role_id: uuid.UUID, data: RoleUpdate
) -> RoleRead:
    role = await find_role(session, role_id, for_update=True)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    if role.code == "ADMIN":
        raise HTTPException(
            status.HTTP_409_CONFLICT, "The administrator role cannot be modified"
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
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Role name already exists"
        ) from exc
    counts = await count_role_users(session, [role.id])
    return role_read(role, counts.get(role.id, 0))


async def set_role_status(
    session: AsyncSession, role_id: uuid.UUID, is_active: bool
) -> RoleRead:
    role = await find_role(session, role_id, for_update=True)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    if role.code == "ADMIN" and not is_active:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "The administrator role cannot be deactivated"
        )
    role.is_active = is_active
    await session.commit()
    counts = await count_role_users(session, [role.id])
    return role_read(role, counts.get(role.id, 0))


async def update_role_permissions(
    session: AsyncSession, role_id: uuid.UUID, data: RolePermissionsUpdate
) -> RoleRead:
    role = await find_role(session, role_id, for_update=True)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    if role.code == "ADMIN":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "The administrator role permissions cannot be modified",
        )
    permissions = await _validated_permissions(session, data.permission_ids)
    existing = {item.permission_id: item for item in role.permissions}
    role.permissions = [
        existing.get(permission.id)
        or RolePermission(permission_id=permission.id, permission=permission)
        for permission in permissions
    ]
    await session.commit()
    counts = await count_role_users(session, [role.id])
    return role_read(role, counts.get(role.id, 0))


async def delete_role(session: AsyncSession, role_id: uuid.UUID) -> None:
    role = await find_role(session, role_id, for_update=True)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    if role.is_system_role:
        raise HTTPException(status.HTTP_409_CONFLICT, "System roles cannot be deleted")
    if await role_has_users(session, role.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This role cannot be deleted because it is currently assigned to one "
            "or more users. Reassign those users to another role before deleting "
            "this role.",
        )
    await session.delete(role)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This role cannot be deleted because it is currently assigned to one "
            "or more users. Reassign those users to another role before deleting "
            "this role.",
        ) from exc
