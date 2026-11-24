from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.permissions.catalog import PERMISSION_GROUPS
from app.modules.permissions.models import Permission
from app.modules.permissions.schemas import PermissionRead
from app.modules.permissions.services import (
    get_permissions as fetch_permissions,
)
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/permissions", tags=["permissions"])


@router.get("/grouped", response_model=ApiResponse[dict[str, list[PermissionRead]]])
async def get_grouped_permissions(
    _: User = Depends(require_permission("permissions.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, list[PermissionRead]]]:
    rows = (
        await session.scalars(
            select(Permission)
            .where(
                Permission.is_active.is_(True), Permission.code.in_(PERMISSION_GROUPS)
            )
            .order_by(Permission.category, Permission.code)
        )
    ).all()
    grouped: defaultdict[str, list[PermissionRead]] = defaultdict(list)
    for permission in rows:
        reviewed = PermissionRead.model_validate(permission)
        grouped[reviewed.category].append(reviewed)
    return ApiResponse[dict[str, list[PermissionRead]]](
        message="Permissions retrieved by module successfully", data=dict(grouped)
    )


@router.get("", response_model=PaginatedApiResponse[PermissionRead])
async def get_permissions(
    _: User = Depends(require_permission("permissions.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
) -> PaginatedApiResponse[PermissionRead]:
    permissions, meta = await fetch_permissions(session, pagination)
    return PaginatedApiResponse[PermissionRead](
        message="Permissions retrieved successfully",
        data=[PermissionRead.model_validate(permission) for permission in permissions],
        meta=meta,
    )
